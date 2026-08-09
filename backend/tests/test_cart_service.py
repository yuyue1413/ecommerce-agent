from unittest import IsolatedAsyncioTestCase
from uuid import uuid4

from fastapi import HTTPException

from app.modules.commerce.cart import service as cart_service


class CartServiceTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.original_delete = getattr(cart_service, "delete_cart_item_by_id", None)
        self.original_update = getattr(cart_service, "update_cart_item_quantity", None)
        self.original_fetch = cart_service.fetch_cart_items

    async def asyncTearDown(self):
        if self.original_delete is None and hasattr(cart_service, "delete_cart_item_by_id"):
            delattr(cart_service, "delete_cart_item_by_id")
        elif self.original_delete is not None:
            cart_service.delete_cart_item_by_id = self.original_delete
        if self.original_update is None and hasattr(cart_service, "update_cart_item_quantity"):
            delattr(cart_service, "update_cart_item_quantity")
        elif self.original_update is not None:
            cart_service.update_cart_item_quantity = self.original_update
        cart_service.fetch_cart_items = self.original_fetch

    async def test_delete_cart_item_returns_updated_cart(self):
        user_id = str(uuid4())
        deleted_item_id = str(uuid4())
        remaining_item_id = str(uuid4())

        async def fake_delete_cart_item_by_id(*, user_id, item_id):
            self.assertEqual(deleted_item_id, str(item_id))
            return True

        async def fake_fetch_cart_items(user_uuid):
            self.assertEqual(user_id, str(user_uuid))
            return [
                {
                    "id": remaining_item_id,
                    "product_id": "p1",
                    "sku_id": None,
                    "quantity": 2,
                    "name": "商品A",
                    "price": 99,
                    "image_url": None,
                }
            ]

        cart_service.delete_cart_item_by_id = fake_delete_cart_item_by_id
        cart_service.fetch_cart_items = fake_fetch_cart_items

        response = await cart_service.delete_cart_item(
            base_url="http://testserver",
            user_id=user_id,
            item_id=deleted_item_id,
        )

        self.assertEqual(1, len(response.items))
        self.assertEqual(2, response.total_quantity)
        self.assertEqual(198.0, response.total_amount)
        self.assertEqual(remaining_item_id, response.items[0].id)

    async def test_update_cart_item_quantity_returns_updated_totals(self):
        user_id = str(uuid4())
        item_id = str(uuid4())

        async def fake_update_cart_item_quantity(*, user_id, item_id, quantity):
            self.assertEqual(3, quantity)
            return True

        async def fake_fetch_cart_items(user_uuid):
            self.assertEqual(user_id, str(user_uuid))
            return [
                {
                    "id": item_id,
                    "product_id": "p1",
                    "sku_id": None,
                    "quantity": 3,
                    "name": "商品A",
                    "price": 88.5,
                    "image_url": None,
                }
            ]

        cart_service.update_cart_item_quantity = fake_update_cart_item_quantity
        cart_service.fetch_cart_items = fake_fetch_cart_items

        response = await cart_service.update_cart_item(
            base_url="http://testserver",
            user_id=user_id,
            item_id=item_id,
            quantity=3,
        )

        self.assertEqual(3, response.total_quantity)
        self.assertEqual(265.5, response.total_amount)

    async def test_update_missing_cart_item_raises_404(self):
        async def fake_update_cart_item_quantity(*, user_id, item_id, quantity):
            return False

        cart_service.update_cart_item_quantity = fake_update_cart_item_quantity

        with self.assertRaises(HTTPException) as context:
            await cart_service.update_cart_item(
                base_url="http://testserver",
                user_id=str(uuid4()),
                item_id=str(uuid4()),
                quantity=2,
            )

        self.assertEqual(404, context.exception.status_code)
        self.assertEqual("CART_ITEM_NOT_FOUND", context.exception.detail["code"])

    async def test_delete_missing_cart_item_raises_404(self):
        async def fake_delete_cart_item_by_id(*, user_id, item_id):
            return False

        cart_service.delete_cart_item_by_id = fake_delete_cart_item_by_id

        with self.assertRaises(HTTPException) as context:
            await cart_service.delete_cart_item(
                base_url="http://testserver",
                user_id=str(uuid4()),
                item_id=str(uuid4()),
            )

        self.assertEqual(404, context.exception.status_code)
        self.assertEqual("CART_ITEM_NOT_FOUND", context.exception.detail["code"])
