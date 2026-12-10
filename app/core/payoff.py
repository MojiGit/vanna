def _option_pnl_at_expiry(pos: dict, price: float) -> float:
    """P&L of a single position at expiry at given underlying price."""
    ptype = pos["type"].lower()
    action = pos["action"].lower()
    quantity = pos.get("quantity", 1)
    premium = pos.get("premium", 0.0)

    if action not in {"buy", "sell"}:
        raise ValueError(f"action must be 'buy' or 'sell', got '{action}'")
    if quantity <= 0:
        raise ValueError(f"quantity must be positive, got {quantity}")
    if ptype not in {"call", "put", "stock"}:
        raise ValueError(f"position type must be 'call', 'put', or 'stock', got '{ptype}'")

    if ptype == "call":
        strike = pos["strike"]
        intrinsic = max(0.0, price - strike)
        if action == "buy":
            pnl = intrinsic - premium
        else:
            pnl = premium - intrinsic
    elif ptype == "put":
        strike = pos["strike"]
        intrinsic = max(0.0, strike - price)
        if action == "buy":
            pnl = intrinsic - premium
        else:
            pnl = premium - intrinsic
    else:  # stock
        if action == "buy":
            pnl = price - premium
        else:
            pnl = premium - price

    return pnl * quantity


def detect_strategy(positions: list) -> str:
    """Detect common strategy names from positions list."""
    calls = [p for p in positions if p["type"].lower() == "call"]
    puts = [p for p in positions if p["type"].lower() == "put"]
    buy_calls = [p for p in calls if p["action"].lower() == "buy"]
    sell_calls = [p for p in calls if p["action"].lower() == "sell"]
    buy_puts = [p for p in puts if p["action"].lower() == "buy"]
    sell_puts = [p for p in puts if p["action"].lower() == "sell"]

    n_bc = len(buy_calls)
    n_sc = len(sell_calls)
    n_bp = len(buy_puts)
    n_sp = len(sell_puts)
    total = n_bc + n_sc + n_bp + n_sp

    if total == 1:
        if n_bc == 1:
            return "Long Call"
        if n_bp == 1:
            return "Long Put"
        if n_sc == 1:
            return "Short Call (Naked)"
        if n_sp == 1:
            return "Short Put"

    if total == 2:
        if n_bc == 1 and n_sc == 1:
            bc_strike = buy_calls[0].get("strike", 0)
            sc_strike = sell_calls[0].get("strike", 0)
            if bc_strike < sc_strike:
                return "Bull Call Spread"
        if n_bp == 1 and n_sp == 1:
            bp_strike = buy_puts[0].get("strike", 0)
            sp_strike = sell_puts[0].get("strike", 0)
            if bp_strike < sp_strike:
                return "Bear Put Spread"
        if n_bc == 1 and n_bp == 1:
            bc_strike = buy_calls[0].get("strike", 0)
            bp_strike = buy_puts[0].get("strike", 0)
            if bc_strike == bp_strike:
                return "Long Straddle"
            return "Long Strangle"
        if n_sc == 1 and n_sp == 1:
            sc_strike = sell_calls[0].get("strike", 0)
            sp_strike = sell_puts[0].get("strike", 0)
            if sc_strike == sp_strike:
                return "Short Straddle"
            return "Short Strangle"

    return "Custom Strategy"


def calculate_payoff(positions: list, underlying_price: float,
                     price_range_pct: float = 0.30) -> dict:
    """
    positions: list of dicts with keys: type (call/put/stock), action (buy/sell),
               strike (optional for stock), quantity, premium
    Returns: strategy_name, net_premium, max_profit, max_loss, breakevens, payoff_curve
    """
    strategy_name = detect_strategy(positions)

    # Net premium: sum of premiums received (sell) minus paid (buy), per unit
    net_premium = 0.0
    for pos in positions:
        q = pos.get("quantity", 1)
        prem = pos.get("premium", 0.0)
        if pos["action"].lower() == "sell":
            net_premium += prem * q
        else:
            net_premium -= prem * q

    # Build payoff curve: 100 points around current underlying price
    low = underlying_price * (1 - price_range_pct)
    high = underlying_price * (1 + price_range_pct)
    prices = [low + (high - low) * i / 99 for i in range(100)]

    payoff_curve = []
    pnl_values = []
    for p in prices:
        total_pnl = sum(_option_pnl_at_expiry(pos, p) for pos in positions)
        payoff_curve.append({"price": round(p, 4), "pnl": round(total_pnl, 4)})
        pnl_values.append(total_pnl)

    # Analytic boundary evaluation: payoff is piecewise-linear, so extremes
    # occur at kink points (strikes) and at the boundaries (spot=0, spot→∞).
    # Evaluate there to get accurate max/min regardless of price_range_pct.
    strikes = [pos.get("strike", 0) for pos in positions if pos.get("strike")]
    far_spot = max(strikes) * 3 if strikes else underlying_price * 3
    analytic_spots = [0.0, far_spot] + strikes
    analytic_pnls = []
    for s in analytic_spots:
        try:
            analytic_pnls.append(sum(_option_pnl_at_expiry(pos, s) for pos in positions))
        except (ValueError, KeyError):
            pass
    all_pnl = pnl_values + analytic_pnls

    # Determine if positions are "open" (unbounded)
    has_naked_short_call = any(
        p["type"].lower() == "call" and p["action"].lower() == "sell"
        for p in positions
    )
    has_long_put = any(
        p["type"].lower() == "put" and p["action"].lower() == "buy"
        for p in positions
    )
    has_long_stock = any(
        p["type"].lower() == "stock" and p["action"].lower() == "buy"
        for p in positions
    )
    has_short_stock = any(
        p["type"].lower() == "stock" and p["action"].lower() == "sell"
        for p in positions
    )
    has_long_call = any(
        p["type"].lower() == "call" and p["action"].lower() == "buy"
        for p in positions
    )

    # max_profit: unlimited if long call or long stock without short call cap
    if has_long_call and not has_naked_short_call:
        max_profit = "unlimited"
    elif has_long_stock and not has_naked_short_call:
        max_profit = "unlimited"
    else:
        max_profit = max(all_pnl)

    # max_loss: unlimited if naked short call or short stock without cap
    if has_naked_short_call and not has_long_call:
        max_loss = "unlimited"
    elif has_short_stock and not has_long_call:
        max_loss = "unlimited"
    else:
        max_loss = min(all_pnl)

    # Breakevens: sign-change interpolation only; flat-zero curve → []
    breakevens = []
    if any(v != 0.0 for v in pnl_values):
        seen = set()
        for i in range(len(pnl_values) - 1):
            p1, p2 = pnl_values[i], pnl_values[i + 1]
            pr1, pr2 = prices[i], prices[i + 1]
            if p1 * p2 < 0:
                be = round(pr1 - p1 * (pr2 - pr1) / (p2 - p1), 4)
                if be not in seen:
                    breakevens.append(be)
                    seen.add(be)

    return {
        "strategy_name": strategy_name,
        "net_premium": round(net_premium, 4),
        "max_profit": max_profit if isinstance(max_profit, str) else round(max_profit, 4),
        "max_loss": max_loss if isinstance(max_loss, str) else round(max_loss, 4),
        "breakevens": breakevens,
        "payoff_curve": payoff_curve,
    }


def _live_pnl_at_scenario(positions: list, underlying_price: float, T: float,
                           volatility: float, risk_free_rate: float) -> float:
    """Compute live P/L of a multi-leg strategy at a given price/vol scenario."""
    from app.core.black_scholes import bs_price
    sign = {"buy": 1, "sell": -1}
    pnl = 0.0
    for leg in positions:
        ptype = leg.get("type", "").lower()
        action = leg.get("action", "buy").lower()
        quantity = leg.get("quantity", 1)
        premium = leg.get("premium", 0.0)
        leg_vol = leg.get("volatility") or volatility

        if action not in {"buy", "sell"}:
            raise ValueError(f"action must be 'buy' or 'sell', got '{action}'")
        if quantity <= 0:
            raise ValueError(f"quantity must be positive, got {quantity}")
        if ptype not in {"call", "put", "stock"}:
            raise ValueError(f"position type must be 'call', 'put', or 'stock', got '{ptype}'")

        s = sign[action]
        if ptype == "stock":
            pnl += s * (underlying_price - premium) * quantity
            continue
        price = bs_price(underlying_price, leg["strike"], T, leg_vol, risk_free_rate, ptype)
        pnl += s * (price - premium) * quantity
    return pnl


def compute_stress_grid(positions: list, underlying_price: float, expiry_days: int,
                        volatility: float, risk_free_rate: float,
                        price_range_pct: float = 0.25,
                        vol_scenarios: list = None) -> dict:
    """
    Compute P/L across a 2D grid of (underlying_price x volatility) scenarios.
    Returns grid, price_steps, vol_steps, current_pnl, worst_case, best_case.
    """
    T = expiry_days / 365.0

    low = underlying_price * (1 - price_range_pct)
    high = underlying_price * (1 + price_range_pct)
    n_steps = 9
    price_steps = [low + (high - low) * i / (n_steps - 1) for i in range(n_steps)]

    if vol_scenarios is None:
        vol_steps = sorted([
            round(volatility * 0.70, 4),
            round(volatility, 4),
            round(volatility * 1.30, 4),
            round(volatility * 1.60, 4),
        ])
    else:
        if any(v <= 0 for v in vol_scenarios):
            raise ValueError("all vol_scenarios must be positive")
        vol_steps = sorted(vol_scenarios)

    current_pnl = _live_pnl_at_scenario(positions, underlying_price, T, volatility, risk_free_rate)

    grid = []
    for price in price_steps:
        for vol in vol_steps:
            pnl = _live_pnl_at_scenario(positions, price, T, vol, risk_free_rate)
            grid.append({"price": round(price, 4), "vol": round(vol, 4), "pnl": round(pnl, 6)})

    worst = min(grid, key=lambda x: x["pnl"])
    best = max(grid, key=lambda x: x["pnl"])

    return {
        "grid": grid,
        "price_steps": [round(p, 4) for p in price_steps],
        "vol_steps": [round(v, 4) for v in vol_steps],
        "current_pnl": round(current_pnl, 6),
        "worst_case": worst,
        "best_case": best,
    }
