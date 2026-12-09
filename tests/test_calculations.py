import pytest
from app.core.black_scholes import bs_greeks, implied_volatility
from app.core.payoff import calculate_payoff


def test_atm_call_greeks():
    """ATM call, 1yr, vol=20%, rf=5% -> price ~10.45, delta ~0.637"""
    result = bs_greeks(S=100, K=100, T=1.0, sigma=0.20, r=0.05, option_type="call")
    assert abs(result["price"] - 10.45) < 0.1, f"price={result['price']}"
    assert abs(result["delta"] - 0.637) < 0.01, f"delta={result['delta']}"


def test_iv_roundtrip():
    """Implied volatility round-trip: extracted IV must equal input vol (±0.001)"""
    S, K, T, sigma, r = 100, 100, 1.0, 0.25, 0.05
    from app.core.black_scholes import bs_price
    market_price = bs_price(S, K, T, sigma, r, "call")
    result = implied_volatility(market_price, S, K, T, r, "call")
    assert result["converged"], "IV did not converge"
    assert abs(result["implied_volatility"] - sigma) < 0.001, f"IV={result['implied_volatility']}"


def test_bull_call_spread_breakeven():
    """Bull call spread: Long 100C @ 3.50, Short 110C @ 1.20 -> breakeven ~102.30"""
    positions = [
        {"type": "call", "action": "buy", "strike": 100, "quantity": 1, "premium": 3.50},
        {"type": "call", "action": "sell", "strike": 110, "quantity": 1, "premium": 1.20},
    ]
    result = calculate_payoff(positions, underlying_price=105.0)
    breakevens = result["breakevens"]
    assert len(breakevens) > 0, "No breakevens found"
    assert any(abs(be - 102.30) < 0.10 for be in breakevens), f"breakevens={breakevens}"
