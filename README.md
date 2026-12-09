# Vanna — Derivatives Analytics API

Options analytics engine: Black-Scholes pricing, Greeks, implied volatility, and payoff diagrams.

## Quick Start

```bash
# Calculate Greeks for an ATM call
curl -X POST http://localhost:8000/v1/greeks \
  -H "X-API-Key: demo-key-free-tier" \
  -H "Content-Type: application/json" \
  -d '{
    "underlying_price": 100,
    "strike": 100,
    "expiry_days": 30,
    "volatility": 0.20,
    "risk_free_rate": 0.05,
    "option_type": "call"
  }'
```

## Authentication

All endpoints (except `/health`, `/docs`) require an `X-API-Key` header.

| Key | Tier |
|-----|------|
| `demo-key-free-tier` | Demo / testing |

Set custom keys via the `VALID_API_KEYS` environment variable (comma-separated).

## Endpoints Reference

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| POST | `/v1/greeks` | Black-Scholes price and Greeks |
| POST | `/v1/iv` | Implied volatility from market price |
| POST | `/v1/payoff` | Payoff curve and strategy analysis at expiry |
| POST | `/v1/strategy` | Full strategy analysis with live Greeks and current P&L |

## MCP Usage

Add to your `claude_desktop_config.json` (or equivalent MCP host config):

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

Available MCP tools:
- `calculate_greeks` — price and Greeks for a single leg
- `calculate_implied_volatility` — Newton-Raphson IV from market price
- `calculate_payoff_tool` — expiry payoff curve and breakevens
- `analyze_strategy` — full multi-leg strategy analysis

## Running Locally

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API docs available at `http://localhost:8000/docs`.

## Running Tests

```bash
pytest tests/ -v
```

---

> **Disclaimer:** For informational purposes only. Not financial advice. Options trading involves significant risk of loss.
