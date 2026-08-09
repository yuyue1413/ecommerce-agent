from pathlib import Path
from unittest import TestCase

from pydantic import ValidationError

from app.modules.users.schemas import LoginRequest, ProfileUpdateRequest, RegisterRequest, UserPublic


class UserAccountContractTest(TestCase):
    def test_auth_contract_uses_account_and_nickname(self):
        login = LoginRequest.model_validate({"account": "buyer01", "password": "secret123"})
        register = RegisterRequest.model_validate({"account": "buyer01", "password": "secret123", "nickname": "买家"})
        user = UserPublic(id="user-1", account=register.account, nickname=register.nickname)

        self.assertEqual("buyer01", login.account)
        self.assertEqual({"id": "user-1", "account": "buyer01", "nickname": "买家"}, user.model_dump())

    def test_profile_patch_only_accepts_nickname(self):
        request = ProfileUpdateRequest.model_validate({"nickname": "新昵称"})

        self.assertEqual("新昵称", request.nickname)
        with self.assertRaises(ValidationError):
            ProfileUpdateRequest.model_validate({"nickname": "新昵称", "account": "new-account"})

    def test_users_account_nickname_migration_exists(self):
        migration = Path(__file__).resolve().parents[2] / "database" / "migrations" / "009_users_account_nickname.sql"
        sql = migration.read_text(encoding="utf-8")

        self.assertIn("RENAME COLUMN username TO account", sql)
        self.assertIn("RENAME COLUMN display_name TO nickname", sql)
        self.assertIn("idx_users_account_unique", sql)
