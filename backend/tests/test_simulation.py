import pytest

from solar_microgrid.simulation import (
    calculate_energy_balance,
    calculate_load_demand,
    calculate_solar_power,
    decide_load_service,
    update_battery_state_of_charge,
)


def test_solar_power_scales_current_with_irradiance() -> None:
    output = calculate_solar_power(
        irradiance=0.5,
        panel_voltage_v=24,
        panel_current_at_full_irradiance_a=5,
    )

    assert output.panel_voltage_v == 24
    assert output.panel_current_a == 2.5
    assert output.solar_power_w == 60


def test_energy_balance_charges_battery_from_surplus_solar() -> None:
    balance = calculate_energy_balance(
        solar_power_w=500,
        load_demand=calculate_load_demand(critical_load_w=60, non_critical_load_w=40),
        battery_state_of_charge_percent=50,
        battery_capacity_wh=1000,
        duration_hours=1,
    )

    assert balance.battery_charge_wh == 400
    assert balance.battery_discharge_wh == 0
    assert balance.battery_state_of_charge_after_percent == 90


def test_energy_balance_discharges_battery_to_cover_deficit() -> None:
    balance = calculate_energy_balance(
        solar_power_w=100,
        load_demand=calculate_load_demand(critical_load_w=100, non_critical_load_w=200),
        battery_state_of_charge_percent=50,
        battery_capacity_wh=1000,
        duration_hours=1,
    )

    assert balance.battery_charge_wh == 0
    assert balance.battery_discharge_wh == 200
    assert balance.battery_state_of_charge_after_percent == 30


def test_battery_state_of_charge_stays_within_limits() -> None:
    assert update_battery_state_of_charge(98, 100, 1000) == 100
    assert update_battery_state_of_charge(2, -100, 1000) == 0


def test_load_decision_preserves_critical_load_first() -> None:
    decision = decide_load_service(
        available_energy_wh=6,
        critical_load_wh=5,
        non_critical_load_wh=4,
    )

    assert decision.critical_load_served_wh == 5
    assert decision.critical_load_shed_wh == 0
    assert decision.non_critical_load_served_wh == 1
    assert decision.non_critical_load_shed_wh == 3


def test_energy_balance_sheds_non_critical_load_before_critical_load() -> None:
    balance = calculate_energy_balance(
        solar_power_w=0,
        load_demand=calculate_load_demand(critical_load_w=50, non_critical_load_w=50),
        battery_state_of_charge_percent=50,
        battery_capacity_wh=100,
        duration_hours=1,
    )

    assert balance.critical_load_served_wh == 50
    assert balance.critical_load_shed_wh == 0
    assert balance.non_critical_load_served_wh == 0
    assert balance.non_critical_load_shed_wh == 50


@pytest.mark.parametrize(
    ("irradiance", "voltage", "current"),
    [
        (-0.01, 24, 5),
        (1.01, 24, 5),
        (0.5, -1, 5),
        (0.5, 24, -1),
    ],
)
def test_solar_calculation_rejects_invalid_inputs(
    irradiance: float,
    voltage: float,
    current: float,
) -> None:
    with pytest.raises(ValueError):
        calculate_solar_power(irradiance, voltage, current)


@pytest.mark.parametrize(
    ("state_of_charge", "energy_change", "capacity"),
    [
        (-1, 0, 100),
        (101, 0, 100),
        (50, 0, 0),
    ],
)
def test_battery_update_rejects_invalid_inputs(
    state_of_charge: float,
    energy_change: float,
    capacity: float,
) -> None:
    with pytest.raises(ValueError):
        update_battery_state_of_charge(state_of_charge, energy_change, capacity)


def test_load_calculation_rejects_negative_demand() -> None:
    with pytest.raises(ValueError):
        calculate_load_demand(critical_load_w=10, non_critical_load_w=-1)


def test_energy_balance_rejects_non_positive_duration() -> None:
    with pytest.raises(ValueError):
        calculate_energy_balance(
            solar_power_w=0,
            load_demand=calculate_load_demand(critical_load_w=0, non_critical_load_w=0),
            battery_state_of_charge_percent=50,
            battery_capacity_wh=100,
            duration_hours=0,
        )
