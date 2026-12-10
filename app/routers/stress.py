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

    m = req.contract_multiplier
    grid_scaled = [StressScenario(price=s["price"], vol=s["vol"], pnl=round(s["pnl"] * m, 6)) for s in result["grid"]]
    current_pnl_scaled = round(result["current_pnl"] * m, 6)
    worst_scaled = StressScenario(
        price=result["worst_case"]["price"],
        vol=result["worst_case"]["vol"],
        pnl=round(result["worst_case"]["pnl"] * m, 6),
    )
    best_scaled = StressScenario(
        price=result["best_case"]["price"],
        vol=result["best_case"]["vol"],
        pnl=round(result["best_case"]["pnl"] * m, 6),
    )
    return StressResponse(
        grid=grid_scaled,
        price_steps=result["price_steps"],
        vol_steps=result["vol_steps"],
        current_pnl=current_pnl_scaled,
        worst_case=worst_scaled,
        best_case=best_scaled,
    )
