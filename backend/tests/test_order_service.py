from datetime import datetime, timezone
from unittest import IsolatedAsyncioTestCase
from uuid import uuid4

from app.modules.commerce.orders import service as order_service
from app.modules.commerce.orders.schemas import CreateOrderRequest


class OrderServiceTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.original_create_order_from_cart = order_service.create_order_from_cart
        self.original_list_orders_for_user = order_service.list_orders_for_user

    async def asyncTearDown(self):
        order_service.create_order_from_cart = self.original_create_order_from_cart
        order_service.list_orders_for_user = self.original_list_orders_for_user

    async def test_create_order_parses_address_snapshot_jsonb_string(self):
        user_id = str(uuid4())
        address_id = str(uuid4())

        async def fake_create_order_from_cart(*, user_id, address_id, clear_cart):
            return _order_row(
                address_snapshot='{"receiver_name":"张三","phone":"13800000000","province":"上海","city":"上海市","detail":"人民路 1 号"}'
            )

        order_service.create_order_from_cart = fake_create_order_from_cart

        response = await order_service.create_order(
            user_id=user_id,
            request=CreateOrderRequest(address_id=address_id),
        )

        self.assertEqual("张三", response.address["receiver_name"])
        self.assertEqual("人民路 1 号", response.address["detail"])

    async def test_list_orders_parses_address_snapshot_jsonb_string(self):
        async def fake_list_orders_for_user(user_id):
            return [_order_row(address_snapshot='{"receiver_name":"李四","phone":"13900000000"}')]

        order_service.list_orders_for_user = fake_list_orders_for_user

        response = await order_service.list_orders(str(uuid4()))

        self.assertEqual(1, len(response.items))
        self.assertEqual("李四", response.items[0].address["receiver_name"])


def _order_row(address_snapshot):
    now = datetime(2026, 6, 3, 10, 0, tzinfo=timezone.utc)
    return {
        "id": uuid4(),
        "status": "pending_payment",
        "total_quantity": 1,
        "total_amount": 99.0,
        "address_snapshot": address_snapshot,
        "items": [
            {
                "id": uuid4(),
                "product_id": "product-1",
                "product_name": "测试商品",
                "image_url": None,
                "unit_price": 99.0,
                "quantity": 1,
                "line_amount": 99.0,
            }
        ],
        "created_at": now,
        "updated_at": now,
    }
