from fastapi.testclient import TestClient

from solar_microgrid.main import app

client = TestClient(app)


def test_health_endpoint_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_local_vite_origin_can_submit_simulation_requests() -> None:
    response = client.options(
        "/api/v1/simulation/step",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_simulation_step_charges_battery_from_surplus_solar() -> None:
    response = client.post(
        "/api/v1/simulation/step",
        json={
            "irradiance": 1,
            "panel_voltage": 24,
            "panel_current_at_full_irradiance": 10,
            "critical_load_w": 100,
            "noncritical_load_w": 50,
            "battery_soc_percent": 50,
            "battery_capacity_wh": 1000,
            "timestep_hours": 1,
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "solar_power_w": 240,
        "total_load_w": 150,
        "served_critical_load_w": 100,
        "served_noncritical_load_w": 50,
        "shed_noncritical_load_w": 0,
        "battery_charge_wh": 90,
        "battery_discharge_wh": 0,
        "battery_soc_percent": 59,
        "operating_status": "solar_surplus",
        "explanation": (
            "Solar generation exceeds the requested load; surplus energy charges "
            "the battery when capacity is available."
        ),
    }


def test_simulation_step_discharges_battery_to_cover_load_deficit() -> None:
    response = client.post(
        "/api/v1/simulation/step",
        json={
            "irradiance": 1,
            "panel_voltage": 10,
            "panel_current_at_full_irradiance": 10,
            "critical_load_w": 100,
            "noncritical_load_w": 200,
            "battery_soc_percent": 50,
            "battery_capacity_wh": 1000,
            "timestep_hours": 1,
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["battery_discharge_wh"] == 200
    assert result["battery_soc_percent"] == 30
    assert result["served_critical_load_w"] == 100
    assert result["served_noncritical_load_w"] == 200
    assert result["operating_status"] == "battery_discharge"


def test_simulation_step_sheds_noncritical_load_when_energy_is_low() -> None:
    response = client.post(
        "/api/v1/simulation/step",
        json={
            "irradiance": 1,
            "panel_voltage": 10,
            "panel_current_at_full_irradiance": 5,
            "critical_load_w": 40,
            "noncritical_load_w": 50,
            "battery_soc_percent": 0,
            "battery_capacity_wh": 100,
            "timestep_hours": 1,
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["served_critical_load_w"] == 40
    assert result["served_noncritical_load_w"] == 10
    assert result["shed_noncritical_load_w"] == 40
    assert result["operating_status"] == "load_shedding"


def test_simulation_step_rejects_invalid_irradiance_or_battery_state() -> None:
    valid_request = {
        "irradiance": 0.5,
        "panel_voltage": 24,
        "panel_current_at_full_irradiance": 5,
        "critical_load_w": 10,
        "noncritical_load_w": 5,
        "battery_soc_percent": 50,
        "battery_capacity_wh": 100,
        "timestep_hours": 1,
    }
    invalid_requests = [
        {**valid_request, "irradiance": 1.1},
        {**valid_request, "battery_soc_percent": 101},
    ]

    for request in invalid_requests:
        response = client.post("/api/v1/simulation/step", json=request)

        assert response.status_code == 422
