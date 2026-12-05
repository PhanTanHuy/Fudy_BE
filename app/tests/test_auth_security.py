import os
import unittest
from unittest.mock import patch
from uuid import uuid4

os.environ["APP_ENV"] = "test"
os.environ["AUTH_TEST_OTP_ENABLED"] = "true"
os.environ["JWT_SECRET_KEY"] = "test-only-signing-key-with-at-least-32-characters"

import jwt

from app.core.config import validate_auth_settings
from app.core.security import (
    create_access_token,
    create_otp_hash,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_otp,
    verify_password,
)
from app.models.enums import RoleName
from app.models.identity import Role, User
from app.schemas.auth import normalize_vietnam_phone


class PhoneNormalizationTests(unittest.TestCase):
    def test_normalizes_national_and_international_vietnam_numbers(self) -> None:
        self.assertEqual(normalize_vietnam_phone("090 123 4567"), "+84901234567")
        self.assertEqual(normalize_vietnam_phone("+84 901234567"), "+84901234567")
        self.assertEqual(normalize_vietnam_phone("84901234567"), "+84901234567")

    def test_rejects_non_mobile_or_invalid_numbers(self) -> None:
        for phone in ("123", "02012345678", "+14155552671"):
            with self.subTest(phone=phone), self.assertRaises(ValueError):
                normalize_vietnam_phone(phone)


class AuthenticationSecurityTests(unittest.TestCase):
    def test_password_hash_is_not_the_password_and_verifies(self) -> None:
        password = "a-long-customer-password"
        hashed = hash_password(password)
        self.assertNotEqual(hashed, password)
        self.assertTrue(verify_password(password, hashed))
        self.assertFalse(verify_password("incorrect-password", hashed))

    def test_test_otp_is_bound_to_a_single_challenge(self) -> None:
        challenge_id = uuid4()
        stored_hash = create_otp_hash(challenge_id)
        self.assertTrue(verify_otp(challenge_id, "3636", stored_hash))
        self.assertFalse(verify_otp(challenge_id, "0000", stored_hash))
        self.assertFalse(verify_otp(uuid4(), "3636", stored_hash))

    def test_access_and_refresh_tokens_cannot_be_interchanged(self) -> None:
        user = User(
            id=uuid4(),
            full_name="Test Customer",
            phone="+84901234567",
            password_hash="not-used-in-token-test",
        )
        user.roles = [Role(name=RoleName.CUSTOMER)]
        access_token = create_access_token(user)
        refresh_token, _ = create_refresh_token(user.id, "test-session-id")

        self.assertEqual(decode_token(access_token, "access")["sub"], str(user.id))
        self.assertEqual(decode_token(refresh_token, "refresh")["sub"], str(user.id))
        with self.assertRaises(jwt.InvalidTokenError):
            decode_token(access_token, "refresh")
        with self.assertRaises(jwt.InvalidTokenError):
            decode_token(refresh_token, "access")

    def test_fixed_otp_configuration_is_rejected_in_production(self) -> None:
        with (
            patch("app.core.config.APP_ENV", "production"),
            patch("app.core.config.AUTH_TEST_OTP_ENABLED", True),
        ):
            with self.assertRaises(RuntimeError):
                validate_auth_settings()


if __name__ == "__main__":
    unittest.main()
