from datetime import datetime, timezone
from unittest import IsolatedAsyncioTestCase, TestCase
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.commerce.addresses import service as address_region_service
from app.modules.commerce.orders import service as order_service
from app.modules.commerce.orders.schemas import AddressRequest


class AddressRequestValidationTest(TestCase):
    def test_rejects_invalid_mainland_phone(self):
        with self.assertRaises(ValidationError):
            AddressRequest(
                receiver_name="张三",
                phone="12800000000",
                province_code="310000",
                city_code="310100",
                district_code="310101",
                street_code="310101001000",
                detail="人民路 1 号",
            )


class AddressRegionServiceTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.original_fetch_regions = address_region_service.fetch_address_regions_by_codes

    async def asyncTearDown(self):
        address_region_service.fetch_address_regions_by_codes = self.original_fetch_regions

    async def test_resolves_valid_region_path(self):
        async def fake_fetch_regions_by_codes(codes):
            return _regions()

        address_region_service.fetch_address_regions_by_codes = fake_fetch_regions_by_codes

        result = await address_region_service.resolve_address_region_path(
            province_code="310000",
            city_code="310100",
            district_code="310101",
            street_code="310101001000",
        )

        self.assertEqual("上海市", result["province"])
        self.assertEqual("南京东路街道", result["street"])

    async def test_rejects_region_hierarchy_mismatch(self):
        regions = _regions()
        regions["310101001000"]["parent_code"] = "310102"

        async def fake_fetch_regions_by_codes(codes):
            return regions

        address_region_service.fetch_address_regions_by_codes = fake_fetch_regions_by_codes

        with self.assertRaises(HTTPException) as raised:
            await address_region_service.resolve_address_region_path(
                province_code="310000",
                city_code="310100",
                district_code="310101",
                street_code="310101001000",
            )

        self.assertEqual(400, raised.exception.status_code)
        self.assertEqual("ADDRESS_REGION_MISMATCH", raised.exception.detail["code"])


class AddressOrderServiceTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.original_resolve_region = order_service.resolve_address_region_path
        self.original_create_address = order_service.create_address_for_user
        self.created_data = None

    async def asyncTearDown(self):
        order_service.resolve_address_region_path = self.original_resolve_region
        order_service.create_address_for_user = self.original_create_address

    async def test_create_address_uses_region_names_from_service(self):
        async def fake_resolve_region(**kwargs):
            return {
                "province_code": kwargs["province_code"],
                "province": "上海市",
                "city_code": kwargs["city_code"],
                "city": "上海市",
                "district_code": kwargs["district_code"],
                "district": "黄浦区",
                "street_code": kwargs["street_code"],
                "street": "南京东路街道",
            }

        async def fake_create_address_for_user(*, user_id, data):
            self.created_data = data
            return _address_row(data)

        order_service.resolve_address_region_path = fake_resolve_region
        order_service.create_address_for_user = fake_create_address_for_user

        response = await order_service.create_address(
            user_id=str(uuid4()),
            request=AddressRequest(
                receiver_name="张三",
                phone="13800000000",
                province_code="310000",
                city_code="310100",
                district_code="310101",
                street_code="310101001000",
                detail="人民路 1 号",
            ),
        )

        self.assertEqual("上海市", self.created_data["province"])
        self.assertEqual("南京东路街道", self.created_data["street"])
        self.assertEqual("310101001000", response.street_code)


def _regions():
    return {
        "310000": _region("310000", None, "province", "上海市"),
        "310100": _region("310100", "310000", "city", "上海市"),
        "310101": _region("310101", "310100", "district", "黄浦区"),
        "310101001000": _region("310101001000", "310101", "street", "南京东路街道"),
    }


def _region(code, parent_code, level, name):
    return {
        "code": code,
        "parent_code": parent_code,
        "level": level,
        "name": name,
        "is_active": True,
    }


def _address_row(data):
    now = datetime(2026, 6, 3, 10, 0, tzinfo=timezone.utc)
    return {
        "id": uuid4(),
        "receiver_name": data["receiver_name"],
        "phone": data["phone"],
        "province_code": data["province_code"],
        "province": data["province"],
        "city_code": data["city_code"],
        "city": data["city"],
        "district_code": data["district_code"],
        "district": data["district"],
        "street_code": data["street_code"],
        "street": data["street"],
        "detail": data["detail"],
        "is_default": bool(data.get("is_default")),
        "created_at": now,
        "updated_at": now,
    }
