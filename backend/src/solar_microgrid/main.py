from typing import Literal

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from solar_microgrid.history import HISTORY_CAPACITY, SimulationHistory
from solar_microgrid.simulation import (
    calculate_energy_balance,
    calculate_load_demand,
    calculate_solar_power,
)


class SimulationStepRequest(BaseModel):
    irradiance: float = Field(ge=0, le=1, allow_inf_nan=False)
    panel_voltage: float = Field(ge=0, allow_inf_nan=False)
    panel_current_at_full_irradiance: float = Field(ge=0, allow_inf_nan=False)
    critical_load_w: float = Field(ge=0, allow_inf_nan=False)
    noncritical_load_w: float = Field(ge=0, allow_inf_nan=False)
    battery_soc_percent: float = Field(ge=0, le=100, allow_inf_nan=False)
    battery_capacity_wh: float = Field(gt=0, allow_inf_nan=False)
    timestep_hours: float = Field(gt=0, allow_inf_nan=False)


class SimulationStepResponse(BaseModel):
    solar_power_w: float
    total_load_w: float
    served_critical_load_w: float
    served_noncritical_load_w: float
    shed_noncritical_load_w: float
    battery_charge_wh: float
    battery_discharge_wh: float
    battery_soc_percent: float
    operating_status: Literal[
        "load_shedding", "battery_discharge", "solar_surplus", "balanced"
    ]
    explanation: str


class SimulationHistoryRecord(BaseModel):
    id: int
    input: SimulationStepRequest
    result: SimulationStepResponse


def create_app() -> FastAPI:
    app = FastAPI(
        title="Smart Solar Microgrid API",
        description="A student project API for simulated solar microgrid monitoring.",
        version="0.1.0",
    )

    app.state.simulation_history = SimulationHistory()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.get("/health", tags=["health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok"}

    @app.post(
        "/api/v1/simulation/step",
        response_model=SimulationStepResponse,
        tags=["simulation"],
    )
    def simulation_step(
        step_request: SimulationStepRequest,
        request: Request,
    ) -> SimulationStepResponse:
        solar_output = calculate_solar_power(
            irradiance=step_request.irradiance,
            panel_voltage_v=step_request.panel_voltage,
            panel_current_at_full_irradiance_a=(
                step_request.panel_current_at_full_irradiance
            ),
        )
        load_demand = calculate_load_demand(
            critical_load_w=step_request.critical_load_w,
            non_critical_load_w=step_request.noncritical_load_w,
        )
        balance = calculate_energy_balance(
            solar_power_w=solar_output.solar_power_w,
            load_demand=load_demand,
            battery_state_of_charge_percent=step_request.battery_soc_percent,
            battery_capacity_wh=step_request.battery_capacity_wh,
            duration_hours=step_request.timestep_hours,
        )

        if (
            balance.non_critical_load_shed_wh > 0
            or balance.critical_load_shed_wh > 0
        ):
            operating_status: Literal[
                "load_shedding", "battery_discharge", "solar_surplus", "balanced"
            ] = "load_shedding"
            explanation = (
                "Available energy is insufficient to serve all requested loads."
            )
        elif balance.battery_discharge_wh > 0:
            operating_status = "battery_discharge"
            explanation = "The battery discharges to help meet the requested load."
        elif balance.solar_energy_wh > balance.requested_load_energy_wh:
            operating_status = "solar_surplus"
            explanation = (
                "Solar generation exceeds the requested load; surplus energy charges "
                "the battery when capacity is available."
            )
        else:
            operating_status = "balanced"
            explanation = (
                "Solar generation and available energy meet the requested load."
            )

        timestep_hours = step_request.timestep_hours
        result = SimulationStepResponse(
            solar_power_w=solar_output.solar_power_w,
            total_load_w=load_demand.total_load_w,
            served_critical_load_w=(
                balance.critical_load_served_wh / timestep_hours
            ),
            served_noncritical_load_w=(
                balance.non_critical_load_served_wh / timestep_hours
            ),
            shed_noncritical_load_w=(
                balance.non_critical_load_shed_wh / timestep_hours
            ),
            battery_charge_wh=balance.battery_charge_wh,
            battery_discharge_wh=balance.battery_discharge_wh,
            battery_soc_percent=balance.battery_state_of_charge_after_percent,
            operating_status=operating_status,
            explanation=explanation,
        )
        request.app.state.simulation_history.add(step_request, result)
        return result

    @app.get(
        "/api/v1/simulation/history",
        response_model=list[SimulationHistoryRecord],
        tags=["simulation"],
    )
    def simulation_history(
        request: Request,
        limit: int = Query(default=HISTORY_CAPACITY, ge=1, le=HISTORY_CAPACITY),
    ) -> list[SimulationHistoryRecord]:
        return request.app.state.simulation_history.latest(limit=limit)

    return app


app = create_app()
