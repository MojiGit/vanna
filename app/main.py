from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.routers import greeks, iv, payoff, strategy
import os

VALID_KEYS = set(os.getenv("VALID_API_KEYS", "demo-key-free-tier").split(","))

SKIP_PATHS = {"/", "/health", "/docs", "/openapi.json", "/redoc", "/robots.txt"}


class APIKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in SKIP_PATHS or path.startswith("/.well-known/"):
            return await call_next(request)
        key = request.headers.get("X-API-Key")
        if not key or key not in VALID_KEYS:
            return JSONResponse(status_code=401, content={"detail": "Invalid or missing API key"})
        return await call_next(request)


app = FastAPI(title="Vanna — Derivatives Analytics API", version="1.0.0")

# Middleware order: outermost first (CORS → auth → router)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.add_middleware(APIKeyMiddleware)


@app.get("/")
async def root():
    return {
        "name": "Vanna",
        "description": "Options analytics API: Black-Scholes pricing, Greeks, implied volatility, and strategy analysis",
        "docs": "https://vannaapi.up.railway.app/docs",
        "github": "https://github.com/MojiGit/vanna",
        "endpoints": ["/v1/greeks", "/v1/iv", "/v1/payoff", "/v1/strategy"],
        "auth": "X-API-Key header required. Demo key: demo-key-free-tier"
    }


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/robots.txt", response_class=PlainTextResponse)
async def robots():
    return "User-agent: *\nAllow: /\n"


@app.get("/.well-known/mcp.json")
async def well_known_mcp():
    return {
        "name": "Vanna",
        "description": "Options analytics API: Black-Scholes pricing, Greeks, implied volatility, and multi-leg strategy analysis",
        "url": "https://vannaapi.up.railway.app",
        "mcp": {"type": "streamable-http", "url": "https://vannaapi.up.railway.app"},
        "api": {"type": "rest", "docs": "https://vannaapi.up.railway.app/docs"},
        "auth": {"type": "api_key", "header": "X-API-Key", "demo": "demo-key-free-tier"},
        "endpoints": ["/v1/greeks", "/v1/iv", "/v1/payoff", "/v1/strategy"],
        "github": "https://github.com/MojiGit/vanna",
    }


app.include_router(greeks.router)
app.include_router(iv.router)
app.include_router(payoff.router)
app.include_router(strategy.router)
