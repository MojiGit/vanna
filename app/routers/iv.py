from fastapi import APIRouter
from app.models import IVRequest, IVResponse
from app.core.black_scholes import implied_volatility

router = APIRouter()


@router.post("/v1/iv", response_model=IVResponse)
async def calculate_iv(req: IVRequest):
    T = req.expiry_days / 365.0
    result = implied_volatility(req.market_price, req.underlying_price, req.strike, T, req.risk_free_rate, req.option_type)
    return IVResponse(**result)
