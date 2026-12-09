from fastapi import APIRouter
from app.models import PayoffRequest, PayoffResponse, PayoffPoint
from app.core.payoff import calculate_payoff

router = APIRouter()


@router.post("/v1/payoff", response_model=PayoffResponse)
async def get_payoff(req: PayoffRequest):
    positions_dicts = [leg.model_dump() for leg in req.positions]
    result = calculate_payoff(positions_dicts, req.underlying_price, req.price_range_pct)
    result["payoff_curve"] = [PayoffPoint(**p) for p in result["payoff_curve"]]
    return PayoffResponse(**result)
