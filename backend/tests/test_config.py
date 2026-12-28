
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
    monkeypatch.setattr(config, "_CORS_ORIGINS_CONFIGURED", True)
    monkeypatch.setattr(
        config,
        "CORS_ORIGINS",
        ["https://app.example.com"],
    )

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


# --------------------------------------------------
# CORS CONFIGURATION TESTS
# --------------------------------------------------

def test_cors_origins_default_to_localhost():
    assert config._parse_cors_origins(None) == [
        "http://localhost:3000",
    ]


def test_cors_origins_parse_multiple_exact_origins():
    result = config._parse_cors_origins(
        "https://app.example.com, https://admin.example.com"
    )

    assert result == [
        "https://app.example.com",
        "https://admin.example.com",
    ]


def test_cors_origins_normalize_and_deduplicate():
    result = config._parse_cors_origins(
        " HTTPS://APP.EXAMPLE.COM, https://app.example.com "
    )

    assert result == ["https://app.example.com"]

def test_cors_origins_normalize_default_ports():
    result = config._parse_cors_origins(
        "HTTPS://APP.EXAMPLE.COM:443, https://app.example.com, "
        "HTTP://LOCALHOST:80, http://localhost"
    )

    assert result == [
        "https://app.example.com",
        "http://localhost",
    ]


def test_cors_origins_preserve_non_default_ports():
    result = config._parse_cors_origins(
        "https://app.example.com:8443, http://localhost:8080"
    )

    assert result == [
        "https://app.example.com:8443",
        "http://localhost:8080",
    ]


def test_cors_origins_preserve_ipv6_format():
    result = config._parse_cors_origins(
        "http://[::1]:80, https://[2001:DB8::1]:8443"
    )

    assert result == [
        "http://[::1]",
        "https://[2001:db8::1]:8443",
    ]


@pytest.mark.parametrize(
    "value",
    [
        "*",
        "https://example.com/path",
        "https://example.com?query=1",
        "https://user:password@example.com",
        "ftp://example.com",
        "not-a-valid-origin",
        "https://bad host.example.com",
        "https://bad_host.example.com",
        "https://example.com?",
        "https://example.com#",
        "https://example.com:99999",
        "https://999.999.999.999",
        "https://-invalid.example.com",
        "https://invalid-.example.com",
    ],
)
def test_cors_origins_reject_invalid_values(value):
    with pytest.raises(ValueError):
        config._parse_cors_origins(value)


def test_production_requires_explicit_cors_origins(monkeypatch):
    mock_valid_jwt_configuration(monkeypatch)

    monkeypatch.setattr(config, "ENVIRONMENT", "production")
    monkeypatch.setattr(
        config,
        "DATABASE_URL",
        "postgresql://user:password@localhost/test_db",
    )
    monkeypatch.setattr(config, "AUTH_COOKIE_SECURE", True)
    monkeypatch.setattr(config, "_CORS_ORIGINS_CONFIGURED", False)
    monkeypatch.setattr(config, "CORS_ORIGINS", [])

    with pytest.raises(
        ValueError,
        match="explicit.*NEXUS_BI_CORS_ORIGINS",
    ):
        config.validate_application_configuration()


def test_production_rejects_http_cors_origins(monkeypatch):
    mock_valid_jwt_configuration(monkeypatch)

    monkeypatch.setattr(config, "ENVIRONMENT", "production")
    monkeypatch.setattr(
        config,
        "DATABASE_URL",
        "postgresql://user:password@localhost/test_db",
    )
    monkeypatch.setattr(config, "AUTH_COOKIE_SECURE", True)
    monkeypatch.setattr(config, "_CORS_ORIGINS_CONFIGURED", True)
    monkeypatch.setattr(config, "CORS_ORIGINS", ["http://app.example.com"])

    with pytest.raises(
        ValueError,
        match="HTTPS origins",
    ):
        config.validate_application_configuration()


def test_production_accepts_valid_https_cors_origins(monkeypatch):
    mock_valid_jwt_configuration(monkeypatch)

    monkeypatch.setattr(config, "ENVIRONMENT", "production")
    monkeypatch.setattr(
        config,
        "DATABASE_URL",
        "postgresql://user:password@localhost/test_db",
    )
    monkeypatch.setattr(config, "AUTH_COOKIE_SECURE", True)
    monkeypatch.setattr(config, "_CORS_ORIGINS_CONFIGURED", True)
    monkeypatch.setattr(
        config,
        "CORS_ORIGINS",
        ["https://app.example.com", "https://admin.example.com"],
    )

    config.validate_application_configuration()
