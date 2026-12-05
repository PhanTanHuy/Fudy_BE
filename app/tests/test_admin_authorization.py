import unittest
from uuid import uuid4

from fastapi import HTTPException

from app.core.dependencies import require_admin
from app.models.enums import RoleName
from app.models.identity import Role, User


def make_user(role_name: RoleName) -> User:
    user = User(
        id=uuid4(),
        full_name="Test User",
        phone="+84901234567",
        password_hash="not-used",
    )
    user.roles = [Role(name=role_name)]
    return user


class AdminAuthorizationTests(unittest.TestCase):
    def test_admin_role_can_access_admin_dependencies(self) -> None:
        admin = make_user(RoleName.ADMIN)
        self.assertIs(require_admin(admin), admin)

    def test_customer_role_is_forbidden_from_admin_dependencies(self) -> None:
        customer = make_user(RoleName.CUSTOMER)
        with self.assertRaises(HTTPException) as raised:
            require_admin(customer)
        self.assertEqual(raised.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
