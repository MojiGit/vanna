from fastapi import APIRouter
from app.models import StrategyRequest, StrategyResponse, PayoffPoint
from app.core.black_scholes import bs_greeks, compute_pop
from app.core.payoff import calculate_payoff

router = APIRouter()


@router.post("/v1/strategy", response_model=StrategyResponse)
async def analyze_strategy(req: StrategyRequest):
    T = req.expiry_days / 365.0
    net_greeks = {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}
    current_pnl = 0.0
    sign = {"buy": 1, "sell": -1}

    for leg in req.positions:
        if leg.type == "stock":
            s = sign[leg.action]
            net_greeks["delta"] += s * leg.quantity
            current_pnl += s * (req.underlying_price - (leg.premium or 0.0)) * leg.quantity
            continue

        leg_vol = leg.volatility if leg.volatility is not None else req.volatility
        greeks = bs_greeks(req.underlying_price, leg.strike, T, leg_vol, req.risk_free_rate, leg.type)
        s = sign[leg.action]
        for k in ("delta", "gamma", "theta", "vega"):
            net_greeks[k] += s * greeks[k] * leg.quantity

        current_pnl += s * (greeks["price"] - leg.premium) * leg.quantity

    positions_dicts = [leg.model_dump() for leg in req.positions]
    payoff = calculate_payoff(positions_dicts, req.underlying_price)

    m = req.contract_multiplier
    payoff_curve = [PayoffPoint(price=p["price"], pnl=round(p["pnl"] * m, 4)) for p in payoff["payoff_curve"]]
    net_premium_scaled = round(payoff["net_premium"] * m, 4)
    max_profit_scaled = payoff["max_profit"] if isinstance(payoff["max_profit"], str) else round(payoff["max_profit"] * m, 4)
    max_loss_scaled = payoff["max_loss"] if isinstance(payoff["max_loss"], str) else round(payoff["max_loss"] * m, 4)
    net_greeks_scaled = {k: round(v * m, 6) for k, v in net_greeks.items()}
    current_pnl_scaled = round(current_pnl * m, 6)

    curve_dicts = [{"price": p.price, "pnl": p.pnl} for p in payoff_curve]
    pop = compute_pop(curve_dicts, req.underlying_price, T, req.risk_free_rate, req.volatility)

    return StrategyResponse(
        strategy_name=payoff["strategy_name"],
        net_premium=net_premium_scaled,
        net_greeks=net_greeks_scaled,
        max_profit=max_profit_scaled,
        max_loss=max_loss_scaled,
        breakevens=payoff["breakevens"],
        payoff_curve=payoff_curve,
        current_pnl=current_pnl_scaled,
        probability_of_profit=pop,
    )
