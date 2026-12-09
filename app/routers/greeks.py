from fastapi import APIRouter
from app.models import GreeksRequest, GreeksResponse
from app.core.black_scholes import bs_greeks

router = APIRouter()


@router.post("/v1/greeks", response_model=GreeksResponse)
async def calculate_greeks(req: GreeksRequest):
    T = req.expiry_days / 365.0
    result = bs_greeks(req.underlying_price, req.strike, T, req.volatility, req.risk_free_rate, req.option_type)
    result = {k: round(v, 6) if isinstance(v, float) else v for k, v in result.items()}
    return GreeksResponse(**result)
