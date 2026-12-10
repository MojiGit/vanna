import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server.mcpserver import MCPServer
from app.core.black_scholes import bs_greeks, implied_volatility, compute_pop
from app.core.payoff import calculate_payoff, compute_stress_grid

mcp = MCPServer("vanna-analytics", version="1.0.0")


def _validation_error(msg: str) -> dict:
    return {"error": "validation_error", "detail": msg}


@mcp.tool(description=(
    "Calculate Black-Scholes price and Greeks for a European option. "
    "Returns: price, intrinsic_value, time_value, delta, gamma, theta (per day), vega (per 1% vol), rho. "
    "option_type: 'call' or 'put'. volatility and risk_free_rate are decimals (e.g. 0.20 = 20%). "
    "underlying_price and strike must be positive. volatility=0 returns intrinsic value. "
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
        T = expiry_days / 365.0
        result = bs_greeks(underlying_price, strike, T, volatility, risk_free_rate, option_type)
        return {k: round(v, 6) if isinstance(v, float) else v for k, v in result.items()}
    except ValueError as e:
        return _validation_error(str(e))


@mcp.tool(description=(
    "Calculate implied volatility from an observed market price using Newton-Raphson iteration. "
    "market_price must be >= intrinsic value (otherwise returns arbitrage-violation error). "
    "Returns: implied_volatility (decimal), implied_volatility_pct, converged (bool), iterations. "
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
        T = expiry_days / 365.0
        return implied_volatility(market_price, underlying_price, strike, T, risk_free_rate, option_type)
    except ValueError as e:
        return _validation_error(str(e))


@mcp.tool(description=(
    "Calculate the expiry payoff curve, breakeven points, max profit and max loss for an options strategy. "
    "positions: list of legs, each with fields: "
    "  type (required): 'call', 'put', or 'stock'; "
    "  action (required): 'buy' or 'sell'; "
    "  strike (required for call/put): float; "
    "  quantity (optional, default 1): number of contracts; "
    "  premium (optional, default 0.0): entry price paid (buy) or received (sell). "
    "Example: [{'type':'call','action':'buy','strike':105,'quantity':1,'premium':3.0},"
    "{'type':'call','action':'sell','strike':110,'quantity':1,'premium':1.5}] = bull call spread."
))
def calculate_payoff_tool(
    positions: list,
    underlying_price: float,
    price_range_pct: float = 0.30,
) -> dict:
    try:
        return calculate_payoff(positions, underlying_price, price_range_pct)
    except (ValueError, KeyError, TypeError) as e:
        return _validation_error(str(e))


@mcp.tool(description=(
    "Analyze a multi-leg options strategy: live Greeks, current P&L, payoff curve at expiry, and strategy name. "
    "positions: list of legs, each with fields: "
    "  type (required): 'call', 'put', or 'stock'; "
    "  action (required): 'buy' or 'sell'; "
    "  strike (required for call/put): float; "
    "  quantity (optional, default 1): number of contracts; "
    "  premium (optional, default 0.0): entry price paid (buy) or received (sell); "
    "  volatility (optional): per-leg IV override as decimal (e.g. 0.25 = 25%); if omitted, uses the top-level volatility. "
    "Use per-leg volatility to model skew — e.g. buy 100-strike at 25% IV, sell 110-strike at 20% IV. "
    "Example bull call spread with skew: [{'type':'call','action':'buy','strike':100,'premium':5.0,'volatility':0.25},"
    "{'type':'call','action':'sell','strike':110,'premium':2.0,'volatility':0.20}]. "
    "volatility and risk_free_rate are decimals (e.g. 0.20 = 20%)."
))
def analyze_strategy(
    positions: list,
    underlying_price: float,
    expiry_days: int,
    volatility: float,
    risk_free_rate: float,
) -> dict:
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
            leg_vol = leg.get("volatility") or volatility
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

    curve_dicts = payoff["payoff_curve"]
    pop = compute_pop(curve_dicts, underlying_price, T, risk_free_rate, volatility)

    return {
        "strategy_name": payoff["strategy_name"],
        "net_premium": payoff["net_premium"],
        "net_greeks": {k: round(v, 6) for k, v in net_greeks.items()},
        "max_profit": payoff["max_profit"],
        "max_loss": payoff["max_loss"],
        "breakevens": payoff["breakevens"],
        "payoff_curve": payoff["payoff_curve"],
        "current_pnl": round(current_pnl, 6),
        "probability_of_profit": pop,
    }


@mcp.tool(description=(
    "Run a 2D stress test: compute live P&L for a multi-leg options strategy across a grid of "
    "underlying price × volatility scenarios. Returns a 9×4 grid (36 scenarios), plus worst/best case. "
    "positions: same schema as analyze_strategy. "
    "vol_scenarios: optional list of absolute volatilities to test (e.g. [0.15, 0.20, 0.30, 0.40]); "
    "if omitted, auto-generates 4 scenarios around the base volatility. "
    "price_range_pct: price grid spans ±this fraction around underlying_price (default 0.25 = ±25%). "
    "volatility and risk_free_rate are decimals."
))
def stress_test(
    positions: list,
    underlying_price: float,
    expiry_days: int,
    volatility: float,
    risk_free_rate: float,
    price_range_pct: float = 0.25,
    vol_scenarios: list = None,
) -> dict:
    try:
        return compute_stress_grid(
            positions, underlying_price, expiry_days, volatility, risk_free_rate,
            price_range_pct, vol_scenarios,
        )
    except (ValueError, KeyError, TypeError) as e:
        return _validation_error(str(e))


if __name__ == "__main__":
    asyncio.run(mcp.run_stdio_async())
