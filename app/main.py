from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.routers import greeks, iv, payoff, strategy
import os

app = FastAPI(title="Vanna — Derivatives Analytics API", version="1.0.0")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

VALID_KEYS = set(os.getenv("VALID_API_KEYS", "demo-key-free-tier").split(","))


@app.middleware("http")
async def api_key_auth(request: Request, call_next):
    if request.url.path in ("/", "/health", "/docs", "/openapi.json", "/redoc"):
        return await call_next(request)
    key = request.headers.get("X-API-Key")
    if not key or key not in VALID_KEYS:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
    return await call_next(request)


@app.get("/health")
async def health():
    return {"status": "ok"}


app.include_router(greeks.router)
app.include_router(iv.router)
app.include_router(payoff.router)
app.include_router(strategy.router)
