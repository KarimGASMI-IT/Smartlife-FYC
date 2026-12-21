"""Événements fictifs du laboratoire SmartLife."""

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from app.lab_profiles import METRIC_PROFILES
from app.metrics import on_login


router = APIRouter(
    prefix="/lab",
    tags=["Simulation"],
)


class LoginSimulation(BaseModel):
    """Validation des événements de connexion simulés."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    user_id: int
    outcome: Literal["success", "failure"]


@router.post("/simulate-login")
def simulate_login(event: LoginSimulation):
    """Simuler une tentative de connexion sans créer de session."""

    profile = METRIC_PROFILES.get(str(event.user_id))

    if profile is None:
        raise HTTPException(
            status_code=404,
            detail="Profil de démonstration inconnu",
        )

    on_login(
        profile["ip"],
        event.outcome == "success",
    )

    return {
        "simulated": True,
        "outcome": event.outcome,
    }
