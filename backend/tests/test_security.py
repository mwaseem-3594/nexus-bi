import pytest

from backend.app.core.security import (
    hash_password,
    verify_password,
    validate_password,
)


def test_hash_password_generates_argon2id_hash():
    password = "NexusBI-Secure-Password-2026!"

    hashed = hash_password(password)

    assert hashed.startswith("$argon2id$")


def test_correct_password_is_verified():
    password = "NexusBI-Secure-Password-2026!"

    hashed = hash_password(password)

    assert verify_password(password, hashed) is True


def test_wrong_password_is_rejected():
    hashed = hash_password("NexusBI-Secure-Password-2026!")

    assert verify_password("WrongPassword123!", hashed) is False


def test_same_password_generates_different_hashes():
    password = "NexusBI-Secure-Password-2026!"

    first_hash = hash_password(password)
    second_hash = hash_password(password)

    assert first_hash != second_hash


def test_short_password_is_rejected():
    with pytest.raises(ValueError):
        hash_password("Short123!")


def test_long_password_is_rejected():
    with pytest.raises(ValueError):
        hash_password("A" * 129)


def test_non_string_password_is_rejected():
    with pytest.raises(ValueError):
        hash_password(None)


def test_invalid_hash_returns_false():
    assert verify_password(
        "NexusBI-Secure-Password-2026!",
        "invalid_hash",
    ) is False


def test_empty_password_returns_false():
    assert verify_password("", "invalid_hash") is False
