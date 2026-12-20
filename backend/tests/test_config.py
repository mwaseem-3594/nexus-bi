
import pytest

from backend.app.core import config, tokens


# --------------------------------------------------
# STORAGE DIRECTORY TESTS
# --------------------------------------------------

def test_ensure_storage_directories(tmp_path, monkeypatch):
    """Required storage directories should be created."""

    storage_dir = tmp_path / "storage"
    datasets_dir = storage_dir / "datasets"

    monkeypatch.setattr(config, "STORAGE_DIR", storage_dir)
    monkeypatch.setattr(config, "DATASETS_DIR", datasets_dir)

    config.ensure_storage_directories()

    assert storage_dir.exists()
    assert datasets_dir.exists()


# --------------------------------------------------
# BOOLEAN CONFIGURATION TESTS
# --------------------------------------------------

@pytest.mark.parametrize(
    "value",
    ["true", "TRUE", "1", "yes", "on"],
)
def test_get_boolean_setting_returns_true(value, monkeypatch):
    monkeypatch.setenv("TEST_BOOLEAN_SETTING", value)

    result = config._get_boolean_setting("TEST_BOOLEAN_SETTING")

    assert result is True


@pytest.mark.parametrize(
    "value",
    ["false", "FALSE", "0", "no", "off"],
)
def test_get_boolean_setting_returns_false(value, monkeypatch):
    monkeypatch.setenv("TEST_BOOLEAN_SETTING", value)

    result = config._get_boolean_setting("TEST_BOOLEAN_SETTING")

    assert result is False


def test_get_boolean_setting_uses_default_when_missing(monkeypatch):
    monkeypatch.delenv("TEST_BOOLEAN_SETTING", raising=False)

    assert config._get_boolean_setting(
        "TEST_BOOLEAN_SETTING",
        default=True,
    ) is True


def test_get_boolean_setting_rejects_invalid_value(monkeypatch):
    monkeypatch.setenv("TEST_BOOLEAN_SETTING", "maybe")

    with pytest.raises(
        ValueError,
        match="TEST_BOOLEAN_SETTING must be set to true or false.",
    ):
        config._get_boolean_setting("TEST_BOOLEAN_SETTING")


# --------------------------------------------------
# APPLICATION CONFIGURATION TESTS
# --------------------------------------------------

def mock_valid_jwt_configuration(monkeypatch):
    """Replace JWT validation with a successful test implementation."""

    monkeypatch.setattr(
        tokens,
        "get_signing_key",
        lambda: "test-signing-key",
    )


@pytest.mark.parametrize(
    "environment",
    ["development", "testing", "production"],
)
def test_supported_environments_are_accepted(
    environment,
    monkeypatch,
):
    mock_valid_jwt_configuration(monkeypatch)

    monkeypatch.setattr(config, "ENVIRONMENT", environment)
    monkeypatch.setattr(
        config,
        "DATABASE_URL",
        "postgresql://user:password@localhost/test_db",
    )
    monkeypatch.setattr(config, "AUTH_COOKIE_SECURE", True)

    config.validate_application_configuration()


def test_invalid_environment_is_rejected(monkeypatch):
    monkeypatch.setattr(config, "ENVIRONMENT", "invalid")

    with pytest.raises(
        ValueError,
        match="NEXUS_BI_ENVIRONMENT must be",
    ):
        config.validate_application_configuration()


def test_jwt_configuration_error_is_propagated(monkeypatch):
    monkeypatch.setattr(config, "ENVIRONMENT", "development")

    def raise_jwt_error():
        raise ValueError("Invalid JWT configuration")

    monkeypatch.setattr(
        tokens,
        "get_signing_key",
        raise_jwt_error,
    )

    with pytest.raises(
        ValueError,
        match="Invalid JWT configuration",
    ):
        config.validate_application_configuration()


def test_production_rejects_sqlite_database(monkeypatch):
    mock_valid_jwt_configuration(monkeypatch)

    monkeypatch.setattr(config, "ENVIRONMENT", "production")
    monkeypatch.setattr(
        config,
        "DATABASE_URL",
        "sqlite:///test.db",
    )
    monkeypatch.setattr(config, "AUTH_COOKIE_SECURE", True)

    with pytest.raises(
        ValueError,
        match="Production requires PostgreSQL",
    ):
        config.validate_application_configuration()


def test_production_requires_secure_cookies(monkeypatch):
    mock_valid_jwt_configuration(monkeypatch)

    monkeypatch.setattr(config, "ENVIRONMENT", "production")
    monkeypatch.setattr(
        config,
        "DATABASE_URL",
        "postgresql://user:password@localhost/test_db",
    )
    monkeypatch.setattr(config, "AUTH_COOKIE_SECURE", False)

    with pytest.raises(
        ValueError,
        match="Production requires",
    ):
        config.validate_application_configuration()
