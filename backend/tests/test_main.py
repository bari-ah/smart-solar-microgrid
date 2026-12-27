from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from solar_microgrid.main import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as test_client:
        yield test_client


def test_health_endpoint_returns_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_local_vite_origin_can_submit_simulation_requests(
    client: TestClient,
) -> None:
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


def test_simulation_step_charges_battery_from_surplus_solar(
    client: TestClient,
) -> None:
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


def test_simulation_step_discharges_battery_to_cover_load_deficit(
    client: TestClient,
) -> None:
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


def test_simulation_step_sheds_noncritical_load_when_energy_is_low(
    client: TestClient,
) -> None:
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


def test_simulation_step_rejects_invalid_irradiance_or_battery_state(
    client: TestClient,
) -> None:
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


def test_history_is_empty_for_a_new_app(client: TestClient) -> None:
    response = client.get("/api/v1/simulation/history")

    assert response.status_code == 200
    assert response.json() == []


def test_successful_simulation_is_saved_in_history(client: TestClient) -> None:
    request_data = {
        "irradiance": 1,
        "panel_voltage": 24,
        "panel_current_at_full_irradiance": 10,
        "critical_load_w": 100,
        "noncritical_load_w": 50,
        "battery_soc_percent": 50,
        "battery_capacity_wh": 1000,
        "timestep_hours": 1,
    }

    step_response = client.post("/api/v1/simulation/step", json=request_data)
    history_response = client.get("/api/v1/simulation/history")

    assert step_response.status_code == 200
    assert history_response.status_code == 200
    assert history_response.json() == [
        {
            "id": 1,
            "input": request_data,
            "result": step_response.json(),
        }
    ]


def test_history_is_newest_first(client: TestClient) -> None:
    for critical_load_w in (10, 20, 30):
        response = client.post(
            "/api/v1/simulation/step",
            json={
                "irradiance": 1,
                "panel_voltage": 24,
                "panel_current_at_full_irradiance": 10,
                "critical_load_w": critical_load_w,
                "noncritical_load_w": 0,
                "battery_soc_percent": 50,
                "battery_capacity_wh": 1000,
                "timestep_hours": 1,
            },
        )
        assert response.status_code == 200

    records = client.get("/api/v1/simulation/history").json()

    assert [record["input"]["critical_load_w"] for record in records] == [30, 20, 10]
    assert [record["id"] for record in records] == [3, 2, 1]


def test_history_keeps_at_most_twenty_records(client: TestClient) -> None:
    for index in range(25):
        response = client.post(
            "/api/v1/simulation/step",
            json={
                "irradiance": 1,
                "panel_voltage": 24,
                "panel_current_at_full_irradiance": 10,
                "critical_load_w": index,
                "noncritical_load_w": 0,
                "battery_soc_percent": 50,
                "battery_capacity_wh": 1000,
                "timestep_hours": 1,
            },
        )
        assert response.status_code == 200

    records = client.get("/api/v1/simulation/history").json()

    assert len(records) == 20
    assert [record["id"] for record in records] == list(range(25, 5, -1))
    assert records[0]["input"]["critical_load_w"] == 24
    assert records[-1]["input"]["critical_load_w"] == 5


def test_invalid_simulation_request_does_not_create_history_record(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/simulation/step",
        json={
            "irradiance": 1.1,
            "panel_voltage": 24,
            "panel_current_at_full_irradiance": 10,
            "critical_load_w": 100,
            "noncritical_load_w": 50,
            "battery_soc_percent": 50,
            "battery_capacity_wh": 1000,
            "timestep_hours": 1,
        },
    )

    assert response.status_code == 422
    assert client.get("/api/v1/simulation/history").json() == []


def test_history_limit_query_parameter(client: TestClient) -> None:
    for load in (10, 20, 30):
        response = client.post(
            "/api/v1/simulation/step",
            json={
                "irradiance": 1,
                "panel_voltage": 24,
                "panel_current_at_full_irradiance": 10,
                "critical_load_w": load,
                "noncritical_load_w": 0,
                "battery_soc_percent": 50,
                "battery_capacity_wh": 1000,
                "timestep_hours": 1,
            },
        )
        assert response.status_code == 200

    response = client.get("/api/v1/simulation/history?limit=2")

    assert response.status_code == 200
    assert [record["input"]["critical_load_w"] for record in response.json()] == [
        30,
        20,
    ]


@pytest.mark.parametrize("limit", ["0", "21", "-1", "invalid"])
def test_history_rejects_invalid_limit(client: TestClient, limit: str) -> None:
    response = client.get(f"/api/v1/simulation/history?limit={limit}")

    assert response.status_code == 422
