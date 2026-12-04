from app.core.security import hash_password, verify_password


def test_argon2_password_round_trip() -> None:
    password = "Test-Password-123!"
    password_hash = hash_password(password)

    assert password_hash.startswith("$argon2")
    assert verify_password(password, password_hash)
    assert not verify_password("Wrong-Password-123!", password_hash)
