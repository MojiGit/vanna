from fastapi import APIRouter
from app.models import StressRequest, StressResponse, StressScenario
from app.core.payoff import compute_stress_grid

router = APIRouter()


@router.post("/v1/stress", response_model=StressResponse)
async def stress_test(req: StressRequest):
    positions_dicts = [leg.model_dump() for leg in req.positions]
    result = compute_stress_grid(
        positions_dicts,
        req.underlying_price,
        req.expiry_days,
        req.volatility,
        req.risk_free_rate,
        req.price_range_pct,
        req.vol_scenarios,
    )
    result["grid"] = [StressScenario(**s) for s in result["grid"]]
    result["worst_case"] = StressScenario(**result["worst_case"])
    result["best_case"] = StressScenario(**result["best_case"])
    return StressResponse(**result)
