# Derivs API — Plan maestro

## Concepto
API de analytics de derivados (opciones financieras) + servidor MCP.
Producto de infraestructura: los usuarios (developers, agentes de IA, apps financieras) llaman la API para obtener cálculos que los LLMs no pueden hacer con precisión por sí solos.

**Posicionamiento:** "ORATS para developers — sin lock-in enterprise, MCP-native, pricing accesible."

## Estado
- Fase: Spec definido — pendiente construcción con Fable
- Fecha spec: 2026-12-09

## Stack técnico
- **Lenguaje:** Python 3.11+
- **Framework:** FastAPI + Uvicorn
- **Math:** numpy, scipy (Black-Scholes, Newton-Raphson para IV)
- **Datos de mercado:** Polygon.io (Phase 2)
- **Auth / API keys:** Unkey (free tier inicial)
- **Hosting:** Railway (~$5-20/mes)
- **Pagos:** Stripe
- **MCP:** mcp Python SDK (wraps endpoints como tools)

## Pricing
| Tier | Precio | Calls/mes |
|---|---|---|
| Free | $0 | 100 |
| Starter | $19/mes | 5,000 |
| Pro | $49/mes | 50,000 |
| Scale | $99/mes | 500,000 |
| Enterprise | custom | ilimitado |

## Fases

### Fase 1 — MVP analytics puro (sin datos de mercado)
Usuario provee todos los inputs. Sin dependencia de Polygon.
Tiempo estimado con Fable: 1-2 sesiones.

Endpoints:
- `POST /v1/greeks`
- `POST /v1/iv`
- `POST /v1/payoff`
- `POST /v1/strategy`

MCP tools correspondientes a cada endpoint.

### Fase 2 — Market data
Integración Polygon.io para obtener datos de mercado automáticamente.
- `GET /v1/chain/{ticker}` — cadena de opciones completa con Greeks calculados
- `GET /v1/unusual/{ticker}` — actividad inusual (vol vs OI)

### Fase 3 — Distribución
- Publicar en Glama MCP registry
- README + docs en GitHub público
- Landing page mínima

## Competidores
- ORATS: $199-899/mes, sin MCP, sin cripto, enterprise-focused
- Polygon.io: datos crudos, sin analytics
- iVolatility: web tool, no API-first
- Deribit API: solo su propio exchange

## Costos operativos
- Fixed mínimo: ~$35/mes (Polygon $29 + Railway $5 + dominio $1)
- Break-even: 2 usuarios Starter ($19×2 = $38)

## Legal
- No requiere licencia financiera (herramienta de cálculo, no asesoramiento)
- ToS con cláusula "informational purposes only, not financial advice"
- Privacy Policy GDPR básica
- Términos de redistribución Polygon.io: analytics calculados permitidos (verificar al suscribir)
