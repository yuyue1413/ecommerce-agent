from __future__ import annotations

from app.core.application import create_application


def test_public_route_contract_is_preserved() -> None:
    application = create_application()
    routes = {
        (method, route.path)
        for route in application.routes
        for method in (getattr(route, "methods", None) or set())
        if route.path.startswith("/api/")
    }
    expected = {
        ("GET", "/api/health"),
        ("GET", "/api/products"),
        ("GET", "/api/products/{product_id}"),
        ("POST", "/api/chat/stream"),
        ("POST", "/api/chat/attachments"),
        ("GET", "/api/chat/sessions"),
        ("GET", "/api/cart/items"),
        ("POST", "/api/cart/items"),
        ("POST", "/api/orders"),
        ("GET", "/api/orders"),
        ("GET", "/api/users/me"),
        ("GET", "/api/rag/search"),
        ("GET", "/api/debug/traces/{trace_id}"),
    }
    assert expected <= routes


def test_openapi_keeps_chat_stream_endpoint() -> None:
    schema = create_application().openapi()
    stream_operation = schema["paths"]["/api/chat/stream"]["post"]
    assert "200" in stream_operation["responses"]
    assert "chat" in stream_operation["tags"]
