from fastapi.testclient import TestClient


def test_health_and_metrics(client: TestClient) -> None:
    assert client.get("/health").json()["status"] == "ok"
    client.get("/api/v1/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "smartwork_app_info" in response.text
    assert "smartwork_http_requests_total" in response.text
    assert 'status="200"' in response.text
