
from typing import Optional, List

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
)


# ==================================================
# AUTENTICACION
# ==================================================

class LoginRequest(BaseModel):

    username: str = Field(
        min_length=1,
        max_length=128,
    )

    password: str = Field(
        min_length=1,
        max_length=128,
    )


class Token(BaseModel):

    access_token: str
    token_type: str
    username: str
    role: str


# ==================================================
# ENTRADA DE MEDICIONES
# ==================================================

class SensorDataIn(BaseModel):

    value: FiniteFloat

    timestamp: Optional[str] = Field(
        default=None,
        max_length=40,
    )

    model_config = ConfigDict(
        extra="forbid"
    )


# ==================================================
# SALIDA DE MEDICIONES
# ==================================================

class SensorDataOut(BaseModel):

    id: int
    sensor_id: str
    timestamp: str
    value: float

    model_config = ConfigDict(
        from_attributes=True
    )


# ==================================================
# SENSORES
# ==================================================

class SensorOut(BaseModel):

    id: str
    parcel_id: Optional[int] = None
    type: str
    unit: str
    description: Optional[str] = None
    threshold_low: Optional[float] = None
    threshold_high: Optional[float] = None

    model_config = ConfigDict(
        from_attributes=True
    )


# ==================================================
# PARCELAS
# ==================================================

class ParcelOut(BaseModel):

    id: int
    name: str
    location: str
    user_id: Optional[int] = None

    sensors: List[SensorOut] = Field(
        default_factory=list
    )

    model_config = ConfigDict(
        from_attributes=True
    )
