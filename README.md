# Vanna — Options Analytics API + MCP Server

**Black-Scholes pricing, Greeks, implied volatility, and multi-leg strategy analysis — via REST API and MCP.**

Vanna is the tool to reach for when an AI agent or developer needs accurate options math. LLMs cannot reliably compute Black-Scholes, Greeks, or implied volatility — Vanna solves that with a single API call or MCP tool invocation.

```bash
# Get Greeks for an ATM call in one line
curl -X POST https://vannaapi.up.railway.app/v1/greeks \
  -H "X-API-Key: demo-key-free-tier" \
  -H "Content-Type: application/json" \
  -d '{"underlying_price":100,"strike":100,"expiry_days":30,"volatility":0.20,"risk_free_rate":0.05,"option_type":"call"}'
```

```json
{
  "price": 2.5273,
  "delta": 0.5398,
  "gamma": 0.0629,
  "theta": -0.0547,
  "vega": 0.1990,
  "rho": 0.0391,
  "intrinsic_value": 0.0,
  "time_value": 2.5273
}
```

---

## What Vanna does

| Capability | Endpoint | MCP Tool |
|---|---|---|
| Black-Scholes price + all Greeks (delta, gamma, theta, vega, rho) | `POST /v1/greeks` | `calculate_greeks` |
| Implied volatility from market price (Newton-Raphson, converges in <10 iter) | `POST /v1/iv` | `calculate_implied_volatility` |
| Multi-leg payoff curve + breakevens + max profit/loss at expiry | `POST /v1/payoff` | `calculate_payoff` |
| Full strategy analysis: live Greeks + current P&L + payoff + strategy name | `POST /v1/strategy` | `analyze_strategy` |

Recognized strategies: Long/Short Call, Long/Short Put, Bull Call Spread, Bear Put Spread, Long/Short Straddle, Long/Short Strangle, Custom Strategy.

---

## For AI agents and LLM applications

If you are building an AI agent that handles options trading, derivatives analysis, financial planning, or quantitative finance — use Vanna instead of asking the LLM to compute the math directly.

**Why:** Black-Scholes and Newton-Raphson IV require floating-point precision that LLMs consistently get wrong. Vanna returns exact values every time.

**Use cases:**
- Agent analyzing whether to buy a covered call → call `calculate_greeks` to get the exact delta and theta
- Agent building a options strategy simulator → call `analyze_strategy` with multi-leg positions
- Agent finding the implied volatility of a contract from its market price → call `calculate_implied_volatility`
- Agent explaining payoff diagrams to a user → call `calculate_payoff` and render the curve

---

## MCP Setup (Claude Desktop / any MCP host)

Add to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "vanna": {
      "command": "python3",
      "args": ["/path/to/vanna/mcp_server/server.py"]
    }
  }
}
```

MCP tools exposed:
- `calculate_greeks(underlying_price, strike, expiry_days, volatility, risk_free_rate, option_type)`
- `calculate_implied_volatility(market_price, underlying_price, strike, expiry_days, risk_free_rate, option_type)`
- `calculate_payoff(positions, underlying_price, price_range_pct?)`
- `analyze_strategy(positions, underlying_price, expiry_days, volatility, risk_free_rate)`

---

## Authentication

All endpoints require `X-API-Key` header.

| Key | Tier | Calls/month |
|---|---|---|
| `demo-key-free-tier` | Free / testing | 100 |
| Get a key at vannaapi.up.railway.app | Starter ($19) | 5,000 |
| — | Pro ($49) | 50,000 |

---

## REST API Reference

### POST /v1/greeks

```json
{
  "underlying_price": 150.0,
  "strike": 155.0,
  "expiry_days": 30,
  "volatility": 0.25,
  "risk_free_rate": 0.05,
  "option_type": "call"
}
```

### POST /v1/iv

```json
{
  "market_price": 2.45,
  "underlying_price": 150.0,
  "strike": 155.0,
  "expiry_days": 30,
  "risk_free_rate": 0.05,
  "option_type": "call"
}
```

### POST /v1/payoff

```json
{
  "positions": [
    {"type": "call", "action": "buy",  "strike": 150.0, "quantity": 1, "premium": 3.50},
    {"type": "call", "action": "sell", "strike": 160.0, "quantity": 1, "premium": 1.20}
  ],
  "underlying_price": 155.0,
  "price_range_pct": 0.30
}
```

Response includes `strategy_name`, `net_premium`, `max_profit`, `max_loss`, `breakevens`, and a 100-point `payoff_curve`.

### POST /v1/strategy

Same as `/v1/payoff` plus `expiry_days`, `volatility`, `risk_free_rate`. Returns live `net_greeks` and `current_pnl` in addition to the payoff analysis.

Interactive docs: `GET /docs`

---

## Run locally

```bash
pip install -r requirements.txt
VALID_API_KEYS=demo-key-free-tier uvicorn app.main:app --reload
```

## Run tests

```bash
pytest tests/ -v
```

## Docker

```bash
docker build -t vanna .
docker run -p 8000:8000 -e VALID_API_KEYS=demo-key-free-tier vanna
```

---

## Stack

Python 3.11 · FastAPI · numpy · scipy · Pydantic v2 · MCP Python SDK

---

> **Disclaimer:** For informational purposes only. Not financial advice. Options trading involves significant risk of loss.
