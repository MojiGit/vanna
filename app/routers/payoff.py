from fastapi import APIRouter
from app.models import PayoffRequest, PayoffResponse, PayoffPoint
from app.core.payoff import calculate_payoff
from app.core.black_scholes import compute_pop

router = APIRouter()


@router.post("/v1/payoff", response_model=PayoffResponse)
async def get_payoff(req: PayoffRequest):
    positions_dicts = [leg.model_dump() for leg in req.positions]
    result = calculate_payoff(positions_dicts, req.underlying_price, req.price_range_pct)
    result["payoff_curve"] = [PayoffPoint(**p) for p in result["payoff_curve"]]

    pop = None
    if req.expiry_days is not None and req.volatility is not None and req.risk_free_rate is not None:
        T = req.expiry_days / 365.0
        curve_dicts = [{"price": p.price, "pnl": p.pnl} for p in result["payoff_curve"]]
        pop = compute_pop(curve_dicts, req.underlying_price, T, req.risk_free_rate, req.volatility)

    return PayoffResponse(**result, probability_of_profit=pop)
