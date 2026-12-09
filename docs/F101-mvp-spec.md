# F101 — MVP Spec completo para Fable

## Contexto para el agente de código
Estás construyendo una API REST de analytics de opciones financieras + un servidor MCP.
El objetivo es que developers y agentes de IA puedan calcular Greeks, volatilidad implícita y payoffs de estrategias con opciones.

**No es un sistema de trading.** No ejecuta órdenes. Solo calcula matemática financiera.

---

## Estructura de archivos a crear

```
derivs-api/
├── app/
│   ├── main.py              # FastAPI app, routers, middleware
│   ├── models.py            # Pydantic request/response models
│   ├── core/
│   │   ├── black_scholes.py # Fórmulas BS: precio, Greeks, IV (Newton-Raphson)
│   │   └── payoff.py        # Cálculo de payoff multi-leg y detección de estrategia
│   └── routers/
│       ├── greeks.py
│       ├── iv.py
│       ├── payoff.py
│       └── strategy.py
├── mcp_server/
│   └── server.py            # MCP server que expone los 4 endpoints como tools
├── tests/
│   └── test_calculations.py # Tests con valores conocidos (verificar con Black-Scholes tablas)
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## Endpoints — Fase 1

### POST /v1/greeks

Calcula precio teórico y Greeks de una opción europea (Black-Scholes).

**Request:**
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

**Response:**
```json
{
  "price": 2.45,
  "intrinsic_value": 0.0,
  "time_value": 2.45,
  "delta": 0.38,
  "gamma": 0.042,
  "theta": -0.052,
  "vega": 0.18,
  "rho": 0.08
}
```

Notas de implementación:
- `theta` en términos de pérdida por día (negativo para long)
- `vega` por punto de volatilidad (1%, no 1 decimal)
- Usar scipy.stats.norm para N(d1), N(d2)

---

### POST /v1/iv

Calcula volatilidad implícita a partir del precio de mercado (Newton-Raphson).

**Request:**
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

**Response:**
```json
{
  "implied_volatility": 0.2501,
  "implied_volatility_pct": 25.01,
  "converged": true,
  "iterations": 4
}
```

Notas:
- Si no converge en 100 iteraciones: `converged: false`, devolver el último valor
- Tolerancia: 1e-6
- Seed inicial para Newton-Raphson: 0.5 (50% vol)

---

### POST /v1/payoff

Calcula el P&L de una estrategia multi-leg al vencimiento.

**Request:**
```json
{
  "positions": [
    {
      "type": "call",
      "action": "buy",
      "strike": 150.0,
      "quantity": 1,
      "premium": 3.50
    },
    {
      "type": "call",
      "action": "sell",
      "strike": 160.0,
      "quantity": 1,
      "premium": 1.20
    }
  ],
  "underlying_price": 155.0,
  "price_range_pct": 0.30
}
```

**Response:**
```json
{
  "strategy_name": "Bull Call Spread",
  "net_premium": -2.30,
  "max_profit": 7.70,
  "max_loss": -2.30,
  "breakevens": [152.30],
  "payoff_curve": [
    {"price": 108.5, "pnl": -2.30},
    {"price": 109.5, "pnl": -2.30},
    ...
    {"price": 201.5, "pnl": 7.70}
  ]
}
```

Notas:
- `payoff_curve`: 100 puntos entre `underlying_price * (1 - price_range_pct)` y `underlying_price * (1 + price_range_pct)`
- `strategy_name`: detectar estrategias comunes (ver tabla abajo)
- Para posiciones en stock: `type: "stock"`, sin `strike`, `premium` = precio de entrada
- `max_profit` / `max_loss`: puede ser "unlimited" (string) para estrategias abiertas

**Detección de estrategias:**
| Patrón | Nombre |
|---|---|
| 1 long call | Long Call |
| 1 long put | Long Put |
| 1 short call | Short Call (Naked) |
| 1 short put | Short Put (Cash-Secured) |
| Long call + short call, mismo vencimiento, call vendida > call comprada | Bull Call Spread |
| Long put + short put, mismo vencimiento, put vendida < put comprada | Bear Put Spread |
| Short call + short put, mismo strike | Short Straddle |
| Long call + long put, mismo strike | Long Straddle |
| Short call OTM + short put OTM | Short Strangle |
| Long call OTM + long put OTM | Long Strangle |
| Si no encaja: | "Custom Strategy" |

---

### POST /v1/strategy

Análisis completo: Greeks agregados + payoff para posición multi-leg con tiempo restante.

**Request:**
```json
{
  "positions": [
    {
      "type": "call",
      "action": "buy",
      "strike": 150.0,
      "quantity": 1,
      "premium": 3.50
    }
  ],
  "underlying_price": 155.0,
  "expiry_days": 30,
  "volatility": 0.25,
  "risk_free_rate": 0.05
}
```

**Response:**
```json
{
  "strategy_name": "Long Call",
  "net_premium": -3.50,
  "net_greeks": {
    "delta": 0.65,
    "gamma": 0.038,
    "theta": -0.055,
    "vega": 0.22
  },
  "max_profit": "unlimited",
  "max_loss": -3.50,
  "breakevens": [153.50],
  "payoff_curve": [...],
  "current_pnl": 1.20
}
```

Nota: `current_pnl` = valor teórico actual - premium pagado.

---

## Autenticación

Implementar API key middleware simple:
- Header: `X-API-Key: <key>`
- Para MVP: lista de keys válidas en variable de entorno `VALID_API_KEYS` (comma-separated)
- Respuesta sin key válida: `401 Unauthorized`
- El free tier usa key hardcodeada para testing: `demo-key-free-tier`

---

## MCP Server (mcp_server/server.py)

Usar el SDK oficial de MCP para Python (`mcp` package).
Exponer 4 tools que llaman los endpoints internamente (no via HTTP — importar directamente las funciones del core):

```python
tools = [
  {
    "name": "calculate_greeks",
    "description": "Calculate Black-Scholes price and Greeks (delta, gamma, theta, vega, rho) for a European option",
    "inputSchema": { ... }  # mismo schema que /v1/greeks request
  },
  {
    "name": "calculate_implied_volatility", ...
  },
  {
    "name": "calculate_payoff", ...
  },
  {
    "name": "analyze_strategy", ...
  }
]
```

---

## Tests mínimos requeridos

Verificar contra valores conocidos:

```python
# Test 1: ATM call, 1 año, vol 20%, rf 5%
# S=100, K=100, T=1, σ=0.20, r=0.05
# Esperado: price ≈ 10.45, delta ≈ 0.637, gamma ≈ 0.019

# Test 2: IV round-trip
# Calcular precio con BS → extraer IV → debe ser igual a vol original (±0.001)

# Test 3: Bull Call Spread breakeven
# Long 100C @ 3.50 + Short 110C @ 1.20
# Net debit: 2.30 → breakeven debe ser 102.30
```

---

## Dockerfile

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## requirements.txt

```
fastapi>=0.104.0
uvicorn>=0.24.0
numpy>=1.26.0
scipy>=1.11.0
pydantic>=2.0.0
mcp>=0.1.0
pytest>=7.4.0
httpx>=0.25.0
```

---

## README.md — secciones obligatorias

1. Quick start (curl example para /v1/greeks)
2. Authentication (cómo usar la demo key)
3. Endpoints reference (tabla con todos los endpoints)
4. MCP usage (cómo instalar el MCP server)
5. Disclaimer: "For informational purposes only. Not financial advice."

---

## Notas para el owner (Manuel)

Después de que Fable construya esto, antes de deployar:
1. Verificar los 3 tests contra calculadoras externas (ej: https://www.optionsprofitcalculator.com/)
2. Testear el delta de un call ATM: debe ser ~0.50
3. Testear que IV de un precio teórico = vol original (round-trip)

La matemática es el único riesgo técnico real. Fable puede cometer errores en los signos de las fórmulas o en los argumentos de las funciones de distribución normal. Revisar con ojos de Financial Engineer.
