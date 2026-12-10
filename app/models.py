from typing import Literal, Optional, Union
from pydantic import BaseModel, Field


class GreeksRequest(BaseModel):
    underlying_price: float
    strike: float
    expiry_days: int = Field(gt=0)
    volatility: float = Field(gt=0)
    risk_free_rate: float
    option_type: Literal["call", "put"]


class GreeksResponse(BaseModel):
    price: float
    intrinsic_value: float
    time_value: float
    delta: float
    gamma: float
    theta: float
    vega: float
    rho: float

    @classmethod
    def model_validate(cls, obj, **kwargs):
        if isinstance(obj, dict):
            obj = {k: round(v, 6) if isinstance(v, float) else v for k, v in obj.items()}
        return super().model_validate(obj, **kwargs)


class IVRequest(BaseModel):
    market_price: float = Field(gt=0)
    underlying_price: float
    strike: float
    expiry_days: int = Field(gt=0)
    risk_free_rate: float
    option_type: Literal["call", "put"]


class IVResponse(BaseModel):
    implied_volatility: float
    implied_volatility_pct: float
    converged: bool
    iterations: int


class OptionLeg(BaseModel):
    type: Literal["call", "put", "stock"]
    action: Literal["buy", "sell"]
    strike: Optional[float] = None
    quantity: int = Field(default=1, gt=0)
    premium: float = 0.0
    volatility: Optional[float] = Field(default=None, gt=0)  # per-leg IV override; falls back to strategy-level volatility


class PayoffRequest(BaseModel):
    positions: list[OptionLeg] = Field(min_length=1)
    underlying_price: float
    price_range_pct: float = 0.30
    expiry_days: Optional[int] = Field(default=None, gt=0)
    volatility: Optional[float] = Field(default=None, gt=0)
    risk_free_rate: Optional[float] = None
    contract_multiplier: int = Field(default=1, ge=1)


class PayoffPoint(BaseModel):
    price: float
    pnl: float


class PayoffResponse(BaseModel):
    strategy_name: str
    net_premium: float
    max_profit: Union[float, str]
    max_loss: Union[float, str]
    breakevens: list[float]
    payoff_curve: list[PayoffPoint]
    probability_of_profit: Optional[float] = None


class StrategyRequest(BaseModel):
    positions: list[OptionLeg] = Field(min_length=1)
    underlying_price: float
    expiry_days: int = Field(gt=0)
    volatility: float = Field(gt=0)
    risk_free_rate: float
    contract_multiplier: int = Field(default=1, ge=1)


class StressScenario(BaseModel):
    price: float
    vol: float
    pnl: float


class StressRequest(BaseModel):
    positions: list[OptionLeg] = Field(min_length=1)
    underlying_price: float
    expiry_days: int = Field(gt=0)
    volatility: float = Field(gt=0)
    risk_free_rate: float
    price_range_pct: float = 0.25
    vol_scenarios: Optional[list[float]] = None
    contract_multiplier: int = Field(default=1, ge=1)


class StressResponse(BaseModel):
    grid: list[StressScenario]
    price_steps: list[float]
    vol_steps: list[float]
    current_pnl: float
    worst_case: StressScenario
    best_case: StressScenario


class StrategyResponse(BaseModel):
    strategy_name: str
    net_premium: float
    net_greeks: dict
    max_profit: Union[float, str]
    max_loss: Union[float, str]
    breakevens: list[float]
    payoff_curve: list[PayoffPoint]
    current_pnl: float
    probability_of_profit: Optional[float] = None
