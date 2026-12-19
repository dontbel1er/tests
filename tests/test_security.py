# -*- coding: utf-8 -*-
"""Тесты паролей и JWT (app.security).

Хеш пароля считается PBKDF2-SHA256, токен подписывается алгоритмом HS256.
Проверяется, что подделка токена и подбор пароля не проходят.
"""

import base64
import time

import jwt
import pytest

from app.config import get_settings
from app.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


class TestHashPassword:
    """Хеш пароля."""

    def test_hash_is_not_plain_password(self):
        digest = hash_password("admin123")
        assert "admin123" not in digest

    def test_format(self):
        algorithm, iterations, salt, digest = hash_password("admin123").split("$")
        assert algorithm == "pbkdf2_sha256"
        assert int(iterations) >= 100_000
        assert base64.b64decode(salt)
        assert base64.b64decode(digest)

    def test_same_password_gives_different_hash(self):
        """Соль случайная: два хеша одного пароля различаются."""
        assert hash_password("admin123") != hash_password("admin123")

    def test_verify_correct_password(self):
        assert verify_password("admin123", hash_password("admin123")) is True

    def test_verify_wrong_password(self):
        assert verify_password("admin124", hash_password("admin123")) is False

    def test_verify_empty_password(self):
        assert verify_password("", hash_password("admin123")) is False

    def test_verify_unicode_password(self):
        digest = hash_password("пароль")
        assert verify_password("пароль", digest) is True


class TestVerifyMalformed:
    """Повреждённый хеш не должен приводить к исключению."""

    @pytest.mark.parametrize(
        "stored",
        [
            "",
            "не-хеш",
            "pbkdf2_sha256$нечисло$соль$даigest",
            "pbkdf2_sha256$260000$не-base64$не-base64",
            "pbkdf2_sha256$260000",
            "wrong_algorithm$260000$c2FsdA==$ZGlnZXN0",
        ],
    )
    def test_malformed_returns_false(self, stored):
        assert verify_password("admin123", stored) is False


class TestAccessToken:
    """JWT-токен доступа."""

    def test_token_contains_subject(self):
        token, _ = create_access_token(subject="1", extra={"login": "admin", "role": "admin"})
        payload = decode_access_token(token)
        assert payload["sub"] == "1"
        assert payload["login"] == "admin"
        assert payload["role"] == "admin"

    def test_expires_in_matches_settings(self):
        _, expires_in = create_access_token(subject="1")
        assert expires_in == get_settings().jwt_expires_minutes * 60

    def test_token_signed_with_project_secret(self):
        token, _ = create_access_token(subject="1")
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[get_settings().jwt_algorithm],
        )
        assert payload["sub"] == "1"

    def test_tampered_token_rejected(self):
        token, _ = create_access_token(subject="1")
        head, payload, signature = token.split(".")
        tampered = f"{head}.{payload}x.{signature}"
        with pytest.raises(jwt.PyJWTError):
            decode_access_token(tampered)

    def test_token_signed_with_other_secret_rejected(self):
        token, _ = create_access_token(subject="1")
        with pytest.raises(jwt.PyJWTError):
            jwt.decode(token, "чужой-секрет", algorithms=["HS256"])

    def test_expired_token_rejected(self):
        settings = get_settings()
        expired = jwt.encode(
            {
                "sub": "1",
                "iat": int(time.time()) - 10_000,
                "exp": int(time.time()) - 5_000,
            },
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        with pytest.raises(jwt.ExpiredSignatureError):
            decode_access_token(expired)

    def test_garbage_token_rejected(self):
        with pytest.raises(jwt.PyJWTError):
            decode_access_token("не-токен")
