import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server.mcpserver import MCPServer
from app.core.black_scholes import bs_greeks, implied_volatility
from app.core.payoff import calculate_payoff

mcp = MCPServer("vanna-analytics", version="1.0.0")


@mcp.tool(description="Calculate Black-Scholes price and Greeks for a European option")
def calculate_greeks(
    underlying_price: float,
    strike: float,
    expiry_days: int,
    volatility: float,
    risk_free_rate: float,
    option_type: str = "call",
) -> dict:
    T = expiry_days / 365.0
    result = bs_greeks(underlying_price, strike, T, volatility, risk_free_rate, option_type)
    return {k: round(v, 6) if isinstance(v, float) else v for k, v in result.items()}


@mcp.tool(description="Calculate implied volatility from an observed market price using Newton-Raphson")
def calculate_implied_volatility(
    market_price: float,
    underlying_price: float,
    strike: float,
    expiry_days: int,
    risk_free_rate: float,
    option_type: str = "call",
) -> dict:
    T = expiry_days / 365.0
    return implied_volatility(market_price, underlying_price, strike, T, risk_free_rate, option_type)


@mcp.tool(description="Calculate expiry payoff curve, breakevens, max profit/loss for an options strategy")
def calculate_payoff_tool(
    positions: list,
    underlying_price: float,
    price_range_pct: float = 0.30,
) -> dict:
    return calculate_payoff(positions, underlying_price, price_range_pct)


@mcp.tool(description="Analyze a multi-leg options strategy: Greeks, current P&L, payoff curve, and strategy name")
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

    for leg in positions:
        ptype = leg.get("type", "").lower()
        action = leg.get("action", "buy").lower()
        quantity = leg.get("quantity", 1)
        premium = leg.get("premium", 0.0)
        s = sign.get(action, 1)

        if ptype == "stock":
            net_greeks["delta"] += s * quantity
            current_pnl += s * (underlying_price - premium) * quantity
            continue

        greeks = bs_greeks(underlying_price, leg["strike"], T, volatility, risk_free_rate, ptype)
        for k in ("delta", "gamma", "theta", "vega"):
            net_greeks[k] += s * greeks[k] * quantity
        current_pnl += s * (greeks["price"] - premium) * quantity

    payoff = calculate_payoff(positions, underlying_price)
    return {
        "strategy_name": payoff["strategy_name"],
        "net_premium": payoff["net_premium"],
        "net_greeks": {k: round(v, 6) for k, v in net_greeks.items()},
        "max_profit": payoff["max_profit"],
        "max_loss": payoff["max_loss"],
        "breakevens": payoff["breakevens"],
        "payoff_curve": payoff["payoff_curve"],
        "current_pnl": round(current_pnl, 6),
    }


if __name__ == "__main__":
    asyncio.run(mcp.run_stdio_async())
