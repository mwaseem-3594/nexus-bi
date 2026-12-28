import backend.app.main as main_module


def test_health_endpoint_remains_liveness_check(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "Nexus BI Backend",
    }


def test_readiness_endpoint_returns_ready_when_database_is_available(
    client,
    monkeypatch,
):
    monkeypatch.setattr(
        main_module,
        "verify_database_connection",
        lambda: None,
    )

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "service": "Nexus BI Backend",
    }


def test_readiness_endpoint_returns_503_when_database_is_unavailable(
    client,
    monkeypatch,
):
    def fail_database_check():
        raise RuntimeError("Database connection failed.")

    monkeypatch.setattr(
        main_module,
        "verify_database_connection",
        fail_database_check,
    )

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "service": "Nexus BI Backend",
    }

    assert "Database connection failed" not in response.text