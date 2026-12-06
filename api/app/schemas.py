"""Modeles de validation des donnees SmartLife."""

from pydantic import BaseModel, Field


class ActivityCreate(BaseModel):
    user_id: int = Field(gt=0)
    steps: int = Field(ge=0, le=100000)
    distance_km: float = Field(ge=0, le=200)
    calories: int = Field(ge=0, le=15000)
    sleep_minutes: int = Field(ge=0, le=1440)
    weight_kg: float = Field(gt=0, le=500)
    heart_rate_avg: int = Field(ge=30, le=220)
    sleep_score: int = Field(ge=0, le=100)
