import math
import numpy as np
from scipy.stats import norm


def bs_price(S, K, T, sigma, r, option_type="call") -> float:
    """Black-Scholes price for European option."""
    if S <= 0 or K <= 0:
        raise ValueError("underlying_price and strike must be positive")
    if sigma <= 0 or T <= 0:
        if option_type == "call":
            return float(max(0.0, S - K))
        else:
            return float(max(0.0, K - S))

    d1 = (math.log(S / K) + (r + sigma ** 2 / 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)

    if option_type == "call":
        price = S * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2)
    else:
        price = K * math.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)

    return float(price)


def bs_greeks(S, K, T, sigma, r, option_type="call") -> dict:
    """Returns dict with keys: price, intrinsic_value, time_value,
    delta, gamma, theta, vega, rho
    - theta: loss per day (negative for long)
    - vega: per 1% vol move (divide by 100 the standard BS vega)
    """
    if S <= 0 or K <= 0:
        raise ValueError("underlying_price and strike must be positive")

    if option_type == "call":
        intrinsic = float(max(0.0, S - K))
    else:
        intrinsic = float(max(0.0, K - S))

    if sigma <= 0 or T <= 0:
        return {
            "price": intrinsic,
            "intrinsic_value": intrinsic,
            "time_value": 0.0,
            "delta": 0.0,
            "gamma": 0.0,
            "theta": 0.0,
            "vega": 0.0,
            "rho": 0.0,
        }

    d1 = (math.log(S / K) + (r + sigma ** 2 / 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)

    n_prime_d1 = norm.pdf(d1)
    sqrt_T = math.sqrt(T)
    exp_rT = math.exp(-r * T)

    if option_type == "call":
        price = S * norm.cdf(d1) - K * exp_rT * norm.cdf(d2)
        delta = norm.cdf(d1)
        theta = (-S * n_prime_d1 * sigma / (2 * sqrt_T) - r * K * exp_rT * norm.cdf(d2)) / 365
        rho = K * T * exp_rT * norm.cdf(d2) / 100
    else:
        price = K * exp_rT * norm.cdf(-d2) - S * norm.cdf(-d1)
        delta = norm.cdf(d1) - 1
        theta = (-S * n_prime_d1 * sigma / (2 * sqrt_T) + r * K * exp_rT * norm.cdf(-d2)) / 365
        rho = -K * T * exp_rT * norm.cdf(-d2) / 100

    gamma = n_prime_d1 / (S * sigma * sqrt_T)
    vega = S * n_prime_d1 * sqrt_T / 100
    time_value = float(price) - intrinsic

    return {
        "price": float(price),
        "intrinsic_value": intrinsic,
        "time_value": float(time_value),
        "delta": float(delta),
        "gamma": float(gamma),
        "theta": float(theta),
        "vega": float(vega),
        "rho": float(rho),
    }


def implied_volatility(market_price, S, K, T, r, option_type="call",
                       max_iter=100, tol=1e-6) -> dict:
    """Newton-Raphson IV. Seed: 0.5.
    Returns dict: implied_volatility, implied_volatility_pct, converged, iterations
    If not converged after max_iter: converged=False, return last value.
    """
    if S <= 0 or K <= 0:
        raise ValueError("underlying_price and strike must be positive")
    if market_price < 0:
        raise ValueError("market_price must be non-negative")
    intrinsic = max(0.0, S - K) if option_type == "call" else max(0.0, K - S)
    if market_price < intrinsic - 1e-6:
        raise ValueError(
            f"market_price {market_price} is below intrinsic value {intrinsic:.4f} "
            f"— arbitrage violation, implied volatility does not exist"
        )

    sigma = 0.5
    converged = False
    iterations = 0

    for i in range(max_iter):
        iterations = i + 1
        try:
            price = bs_price(S, K, T, sigma, r, option_type)
            d1 = (math.log(S / K) + (r + sigma ** 2 / 2) * T) / (sigma * math.sqrt(T))
            vega_std = S * norm.pdf(d1) * math.sqrt(T)

            diff = price - market_price
            if abs(diff) < tol:
                converged = True
                break

            if vega_std < 1e-10:
                break

            sigma = sigma - diff / vega_std
            if sigma <= 0:
                sigma = 1e-6
        except (ValueError, ZeroDivisionError):
            break

    if not converged:
        raise ValueError(
            f"IV solver did not converge after {iterations} iterations. "
            f"Check that market_price ({market_price}) is a realistic quote for this option."
        )

    # Verify result matches market_price within tolerance
    verify_price = bs_price(S, K, T, sigma, r, option_type)
    if abs(verify_price - market_price) > tol * 10:
        raise ValueError(
            f"IV solver converged to sigma={sigma:.4f} but re-priced to {verify_price:.4f} "
            f"vs market_price={market_price}. Result is unreliable."
        )

    return {
        "implied_volatility": float(sigma),
        "implied_volatility_pct": float(sigma * 100),
        "converged": True,
        "iterations": iterations,
    }
