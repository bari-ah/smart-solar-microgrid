"""Deterministic, simplified solar microgrid simulation domain logic.

This model scales panel current linearly with irradiance, treats voltage as
constant, and assumes ideal battery charging and discharging. It is not a
real-world electrical model.
"""

from dataclasses import dataclass
import math


def _require_finite_number(name: str, value: float) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(f"{name} must be a finite number")


def _require_non_negative(name: str, value: float) -> None:
    _require_finite_number(name, value)
    if value < 0:
        raise ValueError(f"{name} must be non-negative")


def _require_state_of_charge(value: float) -> None:
    _require_finite_number("state_of_charge_percent", value)
    if not 0 <= value <= 100:
        raise ValueError("state_of_charge_percent must be between 0 and 100")


@dataclass(frozen=True)
class SolarOutput:
    irradiance: float
    panel_voltage_v: float
    panel_current_a: float
    solar_power_w: float


@dataclass(frozen=True)
class LoadDemand:
    critical_load_w: float
    non_critical_load_w: float

    def __post_init__(self) -> None:
        _require_non_negative("critical_load_w", self.critical_load_w)
        _require_non_negative("non_critical_load_w", self.non_critical_load_w)

    @property
    def total_load_w(self) -> float:
        return self.critical_load_w + self.non_critical_load_w


@dataclass(frozen=True)
class LoadDecision:
    critical_load_served_wh: float
    non_critical_load_served_wh: float
    critical_load_shed_wh: float
    non_critical_load_shed_wh: float


@dataclass(frozen=True)
class EnergyBalance:
    solar_energy_wh: float
    requested_load_energy_wh: float
    critical_load_served_wh: float
    non_critical_load_served_wh: float
    critical_load_shed_wh: float
    non_critical_load_shed_wh: float
    battery_charge_wh: float
    battery_discharge_wh: float
    battery_state_of_charge_before_percent: float
    battery_state_of_charge_after_percent: float


def calculate_solar_power(
    irradiance: float,
    panel_voltage_v: float,
    panel_current_at_full_irradiance_a: float,
) -> SolarOutput:
    """Calculate panel output, treating current as proportional to irradiance."""
    _require_finite_number("irradiance", irradiance)
    if not 0 <= irradiance <= 1:
        raise ValueError("irradiance must be between 0 and 1")
    _require_non_negative("panel_voltage_v", panel_voltage_v)
    _require_non_negative(
        "panel_current_at_full_irradiance_a",
        panel_current_at_full_irradiance_a,
    )

    panel_current_a = panel_current_at_full_irradiance_a * irradiance
    return SolarOutput(
        irradiance=irradiance,
        panel_voltage_v=panel_voltage_v,
        panel_current_a=panel_current_a,
        solar_power_w=panel_voltage_v * panel_current_a,
    )


def calculate_load_demand(
    critical_load_w: float,
    non_critical_load_w: float,
) -> LoadDemand:
    """Create a validated demand split and expose its total through the model."""
    return LoadDemand(
        critical_load_w=critical_load_w,
        non_critical_load_w=non_critical_load_w,
    )


def update_battery_state_of_charge(
    state_of_charge_percent: float,
    energy_change_wh: float,
    battery_capacity_wh: float,
) -> float:
    """Apply signed energy change and clamp the resulting SOC to battery limits."""
    _require_state_of_charge(state_of_charge_percent)
    _require_finite_number("energy_change_wh", energy_change_wh)
    _require_finite_number("battery_capacity_wh", battery_capacity_wh)
    if battery_capacity_wh <= 0:
        raise ValueError("battery_capacity_wh must be greater than zero")

    current_energy_wh = battery_capacity_wh * state_of_charge_percent / 100
    updated_energy_wh = current_energy_wh + energy_change_wh
    updated_soc = updated_energy_wh / battery_capacity_wh * 100
    return min(100.0, max(0.0, updated_soc))


def decide_load_service(
    available_energy_wh: float,
    critical_load_wh: float,
    non_critical_load_wh: float,
) -> LoadDecision:
    """Serve critical demand first, then non-critical demand with remaining energy."""
    _require_non_negative("available_energy_wh", available_energy_wh)
    _require_non_negative("critical_load_wh", critical_load_wh)
    _require_non_negative("non_critical_load_wh", non_critical_load_wh)

    critical_served = min(available_energy_wh, critical_load_wh)
    remaining_energy = available_energy_wh - critical_served
    non_critical_served = min(remaining_energy, non_critical_load_wh)
    return LoadDecision(
        critical_load_served_wh=critical_served,
        non_critical_load_served_wh=non_critical_served,
        critical_load_shed_wh=critical_load_wh - critical_served,
        non_critical_load_shed_wh=non_critical_load_wh - non_critical_served,
    )


def calculate_energy_balance(
    solar_power_w: float,
    load_demand: LoadDemand,
    battery_state_of_charge_percent: float,
    battery_capacity_wh: float,
    duration_hours: float,
) -> EnergyBalance:
    """Balance one interval of solar generation, load demand, and battery energy."""
    _require_non_negative("solar_power_w", solar_power_w)
    _require_state_of_charge(battery_state_of_charge_percent)
    _require_finite_number("battery_capacity_wh", battery_capacity_wh)
    if battery_capacity_wh <= 0:
        raise ValueError("battery_capacity_wh must be greater than zero")
    _require_finite_number("duration_hours", duration_hours)
    if duration_hours <= 0:
        raise ValueError("duration_hours must be greater than zero")
    if not isinstance(load_demand, LoadDemand):
        raise ValueError("load_demand must be a LoadDemand")

    solar_energy_wh = solar_power_w * duration_hours
    critical_load_wh = load_demand.critical_load_w * duration_hours
    non_critical_load_wh = load_demand.non_critical_load_w * duration_hours
    requested_load_energy_wh = critical_load_wh + non_critical_load_wh
    battery_energy_before_wh = (
        battery_capacity_wh * battery_state_of_charge_percent / 100
    )

    decision = decide_load_service(
        available_energy_wh=solar_energy_wh + battery_energy_before_wh,
        critical_load_wh=critical_load_wh,
        non_critical_load_wh=non_critical_load_wh,
    )
    served_load_wh = (
        decision.critical_load_served_wh + decision.non_critical_load_served_wh
    )
    battery_discharge_wh = min(
        battery_energy_before_wh,
        max(0.0, served_load_wh - solar_energy_wh),
    )
    battery_charge_wh = min(
        max(0.0, solar_energy_wh - served_load_wh),
        battery_capacity_wh - battery_energy_before_wh,
    )
    state_of_charge_after = update_battery_state_of_charge(
        state_of_charge_percent=battery_state_of_charge_percent,
        energy_change_wh=battery_charge_wh - battery_discharge_wh,
        battery_capacity_wh=battery_capacity_wh,
    )

    return EnergyBalance(
        solar_energy_wh=solar_energy_wh,
        requested_load_energy_wh=requested_load_energy_wh,
        critical_load_served_wh=decision.critical_load_served_wh,
        non_critical_load_served_wh=decision.non_critical_load_served_wh,
        critical_load_shed_wh=decision.critical_load_shed_wh,
        non_critical_load_shed_wh=decision.non_critical_load_shed_wh,
        battery_charge_wh=battery_charge_wh,
        battery_discharge_wh=battery_discharge_wh,
        battery_state_of_charge_before_percent=battery_state_of_charge_percent,
        battery_state_of_charge_after_percent=state_of_charge_after,
    )
