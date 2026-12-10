import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from app.core.black_scholes import bs_greeks, implied_volatility, compute_pop
from app.core.payoff import calculate_payoff, compute_stress_grid

_READ_ONLY = ToolAnnotations(readOnlyHint=True)

mcp = MCPServer("vanna-analytics", version="1.0.0")


def _validation_error(msg: str) -> dict:
    return {"error": "validation_error", "detail": msg}


@mcp.tool(title="Calculate Greeks", annotations=_READ_ONLY, description=(
    "Calculate Black-Scholes theoretical price and Greeks for a European option. "
    "Use this when you have a volatility and want theoretical value or risk sensitivities. "
    "Use calculate_implied_volatility instead when you have a market price and want to back out vol. "
    "Parameters: "
    "  underlying_price (float, >0): current price of the underlying asset. "
    "  strike (float, >0): option strike price. "
    "  expiry_days (int, >0): calendar days until expiration. "
    "  volatility (float, >=0): annualized implied volatility as decimal (e.g. 0.20 = 20%); 0 returns intrinsic. "
    "  risk_free_rate (float): annualized risk-free rate as decimal (e.g. 0.05 = 5%); negative rates accepted. "
    "  option_type (str): 'call' or 'put' (case-insensitive). Default 'call'. "
    "Returns: price, intrinsic_value, time_value, delta (hedge ratio), gamma (delta sensitivity), "
    "theta (decay per calendar day, negative for long), vega (per 1% vol move), rho (per 1% rate move). "
    "On invalid input returns {error: 'validation_error', detail: '<reason>'}."
))
def calculate_greeks(
    underlying_price: float,
    strike: float,
    expiry_days: int,
    volatility: float,
    risk_free_rate: float,
    option_type: str = "call",
) -> dict:
    try:
        if expiry_days <= 0:
            raise ValueError("expiry_days must be positive")
        if volatility < 0:
            raise ValueError("volatility must be non-negative")
        T = expiry_days / 365.0
        result = bs_greeks(underlying_price, strike, T, volatility, risk_free_rate, option_type)
        return {k: round(v, 6) if isinstance(v, float) else v for k, v in result.items()}
    except ValueError as e:
        return _validation_error(str(e))


@mcp.tool(title="Calculate Implied Volatility", annotations=_READ_ONLY, description=(
    "Back out implied volatility (IV) from an observed market price using Newton-Raphson. "
    "Use this when you have a market quote and want to know the vol the market is pricing in. "
    "Use calculate_greeks instead when you already have a vol and want theoretical price or Greeks. "
    "Parameters: "
    "  market_price (float, >0): observed market price of the option (bid, ask, or mid). "
    "  underlying_price (float, >0): current price of the underlying asset. "
    "  strike (float, >0): option strike price. "
    "  expiry_days (int, >0): calendar days until expiration. "
    "  risk_free_rate (float): annualized risk-free rate as decimal (e.g. 0.05 = 5%); negative rates accepted. "
    "  option_type (str): 'call' or 'put' (case-insensitive). Default 'call'. "
    "Returns: implied_volatility (decimal), implied_volatility_pct (percentage), converged (bool), iterations (int). "
    "Raises validation_error if market_price is below intrinsic (arbitrage violation), "
    "equals intrinsic (IV undefined at zero time value), or expiry_days <= 0. "
    "Converges in <10 iterations on liquid strikes; may not converge on deep OTM or extreme inputs. "
    "On invalid input returns {error: 'validation_error', detail: '<reason>'}."
))
def calculate_implied_volatility(
    market_price: float,
    underlying_price: float,
    strike: float,
    expiry_days: int,
    risk_free_rate: float,
    option_type: str = "call",
) -> dict:
    try:
        if expiry_days <= 0:
            raise ValueError("expiry_days must be positive")
        T = expiry_days / 365.0
        return implied_volatility(market_price, underlying_price, strike, T, risk_free_rate, option_type)
    except ValueError as e:
        return _validation_error(str(e))


@mcp.tool(name="calculate_payoff", title="Calculate Payoff", annotations=_READ_ONLY, description=(
    "Calculate the expiry payoff curve, breakeven points, max profit and max loss for an options strategy. "
    "Use for strategy diagrams and expiry-only analysis. Use analyze_strategy for live Greeks and PoP. "
    "Parameters: "
    "  positions (list): legs of the strategy; each leg is an object with: "
    "    type (required): 'call', 'put', or 'stock'; "
    "    action (required): 'buy' or 'sell'; "
    "    strike (required for call/put): float — the option strike price; "
    "    quantity (optional, default 1): number of units; "
    "    premium (optional, default 0.0): entry price paid (buy) or received (sell). "
    "  underlying_price (float, >0): current spot price, used to center the payoff curve. "
    "  price_range_pct (float, default 0.30): payoff curve spans ±30% around underlying_price. "
    "  contract_multiplier (int, default 1): scales all P&L by this factor; use 100 for equity options. "
    "Returns: strategy_name, net_premium, max_profit, max_loss, breakevens, payoff_curve (100 points). "
    "max_profit/max_loss are analytic (evaluated at strikes + boundaries), not grid artifacts. "
    "Example positions for bull call spread: "
    "[{'type':'call','action':'buy','strike':105,'quantity':1,'premium':3.0},"
    "{'type':'call','action':'sell','strike':110,'quantity':1,'premium':1.5}]"
))
def calculate_payoff_tool(
    positions: list,
    underlying_price: float,
    price_range_pct: float = 0.30,
    contract_multiplier: int = 1,
) -> dict:
    try:
        result = calculate_payoff(positions, underlying_price, price_range_pct)
        m = contract_multiplier
        result["payoff_curve"] = [{"price": p["price"], "pnl": round(p["pnl"] * m, 4)} for p in result["payoff_curve"]]
        result["net_premium"] = round(result["net_premium"] * m, 4)
        if isinstance(result["max_profit"], float):
            result["max_profit"] = round(result["max_profit"] * m, 4)
        if isinstance(result["max_loss"], float):
            result["max_loss"] = round(result["max_loss"] * m, 4)
        return result
    except (ValueError, KeyError, TypeError) as e:
        return _validation_error(str(e))


@mcp.tool(title="Analyze Strategy", annotations=_READ_ONLY, description=(
    "Full strategy analysis: live Greeks, current P&L, expiry payoff, strategy name, and probability of profit. "
    "Use this as the primary tool for evaluating a multi-leg options position. "
    "Parameters: "
    "  positions (list): legs of the strategy; each leg is an object with: "
    "    type (required): 'call', 'put', or 'stock'; "
    "    action (required): 'buy' or 'sell'; "
    "    strike (required for call/put): float — the option strike price; "
    "    quantity (optional, default 1): number of units; "
    "    premium (optional, default 0.0): entry price paid (buy) or received (sell); "
    "    volatility (optional): per-leg IV override as decimal — use to model skew across strikes. "
    "  underlying_price (float, >0): current spot price. "
    "  expiry_days (int, >0): calendar days until expiration. "
    "  volatility (float, >=0): baseline annualized vol as decimal (e.g. 0.20 = 20%); per-leg vol overrides this. "
    "  risk_free_rate (float): annualized rate as decimal (e.g. 0.05 = 5%); negative rates accepted. "
    "  contract_multiplier (int, default 1): scales all P&L and Greeks; use 100 for equity options. "
    "Returns: strategy_name, net_premium, net_greeks (delta/gamma/theta/vega), current_pnl, "
    "max_profit, max_loss, breakevens, payoff_curve, probability_of_profit. "
    "Per-leg volatility example: buy 100-strike at 25% IV, sell 110-strike at 20% IV to model skew."
))
def analyze_strategy(
    positions: list,
    underlying_price: float,
    expiry_days: int,
    volatility: float,
    risk_free_rate: float,
    contract_multiplier: int = 1,
) -> dict:
    try:
        if expiry_days <= 0:
            raise ValueError("expiry_days must be positive")
        if volatility < 0:
            raise ValueError("volatility must be non-negative")
    except ValueError as e:
        return _validation_error(str(e))

    T = expiry_days / 365.0
    sign = {"buy": 1, "sell": -1}
    net_greeks = {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}
    current_pnl = 0.0

    try:
        for leg in positions:
            ptype = leg.get("type", "").lower()
            action = leg.get("action", "buy").lower()
            quantity = leg.get("quantity", 1)
            premium = leg.get("premium", 0.0)
            leg_vol = leg.get("volatility")
            if leg_vol is not None and leg_vol < 0:
                raise ValueError(f"per-leg volatility must be non-negative, got {leg_vol}")
            leg_vol = leg_vol or volatility
            s = sign.get(action, 1)

            if ptype == "stock":
                net_greeks["delta"] += s * quantity
                current_pnl += s * (underlying_price - premium) * quantity
                continue

            greeks = bs_greeks(underlying_price, leg["strike"], T, leg_vol, risk_free_rate, ptype)
            for k in ("delta", "gamma", "theta", "vega"):
                net_greeks[k] += s * greeks[k] * quantity
            current_pnl += s * (greeks["price"] - premium) * quantity
    except (ValueError, KeyError, TypeError) as e:
        return _validation_error(str(e))

    try:
        payoff = calculate_payoff(positions, underlying_price)
    except (ValueError, KeyError, TypeError) as e:
        return _validation_error(str(e))

    m = contract_multiplier
    curve_scaled = [{"price": p["price"], "pnl": round(p["pnl"] * m, 4)} for p in payoff["payoff_curve"]]
    pop = compute_pop(curve_scaled, underlying_price, T, risk_free_rate, volatility)

    return {
        "strategy_name": payoff["strategy_name"],
        "net_premium": round(payoff["net_premium"] * m, 4),
        "net_greeks": {k: round(v * m, 6) for k, v in net_greeks.items()},
        "max_profit": payoff["max_profit"] if isinstance(payoff["max_profit"], str) else round(payoff["max_profit"] * m, 4),
        "max_loss": payoff["max_loss"] if isinstance(payoff["max_loss"], str) else round(payoff["max_loss"] * m, 4),
        "breakevens": payoff["breakevens"],
        "payoff_curve": curve_scaled,
        "current_pnl": round(current_pnl * m, 6),
        "probability_of_profit": pop,
    }


@mcp.tool(title="Stress Test", annotations=_READ_ONLY, description=(
    "Run a 2D stress test: live P&L across a grid of underlying price × volatility scenarios. "
    "Use to answer 'what happens to my position if spot moves ±20% and vol spikes?' "
    "Parameters: "
    "  positions (list): same schema as analyze_strategy (type, action, strike, quantity, premium, volatility). "
    "  underlying_price (float, >0): current spot price — grid is centered here. "
    "  expiry_days (int, >0): calendar days until expiration. "
    "  volatility (float, >=0): base volatility as decimal; used to price legs and auto-generate vol scenarios. "
    "  risk_free_rate (float): annualized rate as decimal (e.g. 0.05 = 5%). "
    "  price_range_pct (float, default 0.25): price grid spans ±25% around underlying_price (9 steps). "
    "  vol_scenarios (list[float], optional): explicit vol levels to test (e.g. [0.15, 0.25, 0.40, 0.60]); "
    "    if omitted, auto-generates 4 steps at 70%/100%/130%/160% of base volatility. "
    "  contract_multiplier (int, default 1): scales all P&L; use 100 for equity options. "
    "Returns: grid (36 rows: price × vol → pnl), price_steps, vol_steps, current_pnl, worst_case, best_case."
))
def stress_test(
    positions: list,
    underlying_price: float,
    expiry_days: int,
    volatility: float,
    risk_free_rate: float,
    price_range_pct: float = 0.25,
    vol_scenarios: list = None,
    contract_multiplier: int = 1,
) -> dict:
    try:
        if expiry_days <= 0:
            raise ValueError("expiry_days must be positive")
        if volatility < 0:
            raise ValueError("volatility must be non-negative")
        result = compute_stress_grid(
            positions, underlying_price, expiry_days, volatility, risk_free_rate,
            price_range_pct, vol_scenarios,
        )
        m = contract_multiplier
        result["grid"] = [{"price": s["price"], "vol": s["vol"], "pnl": round(s["pnl"] * m, 6)} for s in result["grid"]]
        result["current_pnl"] = round(result["current_pnl"] * m, 6)
        result["worst_case"] = {**result["worst_case"], "pnl": round(result["worst_case"]["pnl"] * m, 6)}
        result["best_case"] = {**result["best_case"], "pnl": round(result["best_case"]["pnl"] * m, 6)}
        return result
    except (ValueError, KeyError, TypeError) as e:
        return _validation_error(str(e))


if __name__ == "__main__":
    asyncio.run(mcp.run_stdio_async())
