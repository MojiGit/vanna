# Vanna — Options Analytics API + MCP Server

**Black-Scholes pricing, Greeks, implied volatility, and multi-leg strategy analysis — via REST API and MCP.**

[![Glama](https://glama.ai/mcp/connectors/app.railway.up.vannaapi/vanna/badges/score.svg)](https://glama.ai/mcp/connectors/app.railway.up.vannaapi/vanna)

LLMs cannot reliably compute Black-Scholes or implied volatility. Vanna does — with a single API call or MCP tool invocation, returning structured results an agent can reason on directly.

```bash
curl -X POST https://vannaapi.up.railway.app/v1/greeks \
  -H "X-API-Key: vanna-public" \
  -H "Content-Type: application/json" \
  -d '{"underlying_price":100,"strike":100,"expiry_days":30,"volatility":0.20,"risk_free_rate":0.05,"option_type":"call"}'
```

```json
{
  "price": 2.4934,
  "delta": 0.5398,
  "gamma": 0.0692,
  "theta": -0.0547,
  "vega": 0.1138,
  "rho": 0.0391,
  "intrinsic_value": 0.0,
  "time_value": 2.4934
}
```

---

## What Vanna does

| Capability | REST endpoint | MCP tool |
|---|---|---|
| Black-Scholes price + all Greeks (Δ, Γ, Θ, ν, ρ) | `POST /v1/greeks` | `calculate_greeks` |
| Implied volatility from market price (Newton-Raphson, <10 iter) | `POST /v1/iv` | `calculate_implied_volatility` |
| Multi-leg payoff curve + exact breakevens + max P&L at expiry | `POST /v1/payoff` | `calculate_payoff` |
| Full strategy: live Greeks + current P&L + payoff + name + PoP | `POST /v1/strategy` | `analyze_strategy` |
| 2D stress test: P&L across price × vol grid (9×4 scenarios) | `POST /v1/stress` | `stress_test` |

Recognized strategies: Long/Short Call, Long/Short Put, Bull/Bear Call/Put Spread, Long/Short Straddle, Long/Short Strangle, Custom.

---

## MCP — remote (no install)

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "vanna": {
      "type": "sse",
      "url": "https://vannaapi.up.railway.app/transport/sse"
    }
  }
}
```

MCP tools require no API key.

## MCP — local (stdio)

```bash
git clone https://github.com/MojiGit/vanna
pip install -r requirements.txt
```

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

---

## Use in an agent

### Anthropic SDK (Python)

```python
from anthropic import Anthropic

client = Anthropic()
response = client.messages.create(
    model="claude-opus-5-5",
    max_tokens=1024,
    betas=["mcp-client-2025-11-20"],
    mcp_servers=[{"type": "url", "url": "https://vannaapi.up.railway.app/transport/sse", "name": "vanna"}],
    tools=[{"type": "mcp_toolset", "mcp_server_name": "vanna"}],
    messages=[{"role": "user", "content": "What's the IV on a call at 100 strike, spot 102, 30 days, 5% rate, market price $3.50?"}],
)
print(response.content)
```

### OpenAI Agents SDK (Python)

```python
from agents import Agent
from agents.mcp import MCPServerSse

vanna = MCPServerSse(url="https://vannaapi.up.railway.app/transport/sse")
agent = Agent(name="options-analyst", model="gpt-4o", mcp_servers=[vanna])
```

---

## Tools

### `calculate_greeks`
```
underlying_price, strike, expiry_days, volatility, risk_free_rate, option_type="call"
```
Returns `price`, `intrinsic_value`, `time_value`, `delta`, `gamma`, `theta` (per day), `vega` (per 1% vol), `rho`.

### `calculate_implied_volatility`
```
market_price, underlying_price, strike, expiry_days, risk_free_rate, option_type="call"
```
Returns `implied_volatility` (decimal), `implied_volatility_pct`, `converged`, `iterations`. Raises a validation error if `market_price` is below intrinsic (arbitrage violation) or equals intrinsic (IV undefined at zero time value).

### `calculate_payoff`
```
positions, underlying_price, price_range_pct=0.30, contract_multiplier=1
```
Returns `strategy_name`, `net_premium`, `max_profit`, `max_loss`, `breakevens`, `payoff_curve` (100 points).

`max_profit` and `max_loss` are computed analytically at the payoff kink points (all strikes, spot=0, far-OTM), not from the grid — accurate regardless of `price_range_pct`.

Optionally add `expiry_days`, `volatility`, `risk_free_rate` to also get `probability_of_profit`.

### `analyze_strategy`
```
positions, underlying_price, expiry_days, volatility, risk_free_rate, contract_multiplier=1
```
Returns everything from `calculate_payoff` plus live `net_greeks`, `current_pnl`, and `probability_of_profit`.

### `stress_test`
```
positions, underlying_price, expiry_days, volatility, risk_free_rate,
price_range_pct=0.25, vol_scenarios=None, contract_multiplier=1
```
Returns a 9×4 P&L grid across price and vol scenarios, plus `worst_case` and `best_case` entries.

**Positions schema** (all tools):

| Field | Required | Description |
|---|---|---|
| `type` | yes | `"call"`, `"put"`, or `"stock"` |
| `action` | yes | `"buy"` or `"sell"` |
| `strike` | for call/put | float |
| `quantity` | no | number of units (default 1) |
| `premium` | no | entry price paid or received (default 0.0) |
| `volatility` | no | per-leg IV override (decimal, e.g. `0.25`); overrides top-level `volatility` for this leg |

**`contract_multiplier`**: scales all P&L outputs. Set to `100` for standard equity options (1 contract = 100 shares). Default `1` returns per-unit P&L.

Per-leg `volatility` lets you model skew: buy the 100-strike at 25% IV, sell the 110-strike at 20% IV.

**Example — bull call spread with skew:**
```json
{
  "positions": [
    {"type": "call", "action": "buy",  "strike": 100, "premium": 5.0, "volatility": 0.25},
    {"type": "call", "action": "sell", "strike": 110, "premium": 2.0, "volatility": 0.20}
  ],
  "underlying_price": 105,
  "expiry_days": 30,
  "volatility": 0.22,
  "risk_free_rate": 0.05
}
```

---

## Error handling

Validation errors return HTTP 400 with a structured body — distinguishable from server faults (500):

```json
{ "error": "validation_error", "detail": "market_price 1.0 is below intrinsic value 50.0000 — arbitrage violation, implied volatility does not exist" }
```

MCP tools return the same `{"error": "validation_error", "detail": "..."}` as tool content when inputs are invalid.

---

## Authentication

API key required via `X-API-Key` header. MCP tools are unauthenticated.

| Key | Tier |
|---|---|
| `vanna-public` | Public access |

For higher rate limits, open an issue or reach out via GitHub.

---

## Model scope

Vanna implements flat-vol Black-Scholes (European options, no dividends):

- **Accurate for:** sanity-checking quotes, payoff diagrams, IV back-outs, stress testing, building agents that reason about options positions
- **Not designed for:** production risk on American-style equity options, skew-sensitive analysis without per-leg vol, dividend-paying underlyings

Roadmap: continuous dividend yield (Merton model) in v1.2 · American options (CRR binomial tree) in v2.

---

## Run locally

```bash
pip install -r requirements.txt
VALID_API_KEYS=vanna-public uvicorn app.main:app --reload
```

```bash
pytest tests/ -v
```

## Docker

```bash
docker build -t vanna .
docker run -p 8000:8000 -e VALID_API_KEYS=vanna-public vanna
```

---

## Stack

Python 3.11 · FastAPI · numpy · scipy · Pydantic v2 · MCP Python SDK

---

> **Disclaimer:** For informational purposes only. Not financial advice. Options trading involves significant risk of loss.
