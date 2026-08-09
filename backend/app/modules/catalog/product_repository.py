from decimal import Decimal
import json
from typing import Any

from app.core.database import get_database_pool
from app.core.errors import DatabaseUnavailableError


CATEGORY_ALIASES = {
    "食品生活": ["食品生活", "食品饮料", "休闲食品", "生活日用", "生活用品", "家居生活", "日用百货"],
    "服饰": ["服饰", "服装", "衣服", "男装", "女装", "鞋服"],
    "护肤": ["护肤", "护肤品", "美妆护肤", "洗面奶", "洁面", "精华", "面霜"],
    "手机": ["手机", "智能手机", "手机数码", "数码", "电子产品", "3C数码", "通讯"],
    "数码": ["数码", "手机数码", "智能手机", "手机", "电子产品", "3C数码"],
}


async def fetch_products(
    *,
    page: int,
    page_size: int,
    category: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
) -> tuple[list[dict[str, Any]], int]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    conditions: list[str] = []
    params: list[Any] = []

    if category:
        params.append(_category_filter_values(category))
        conditions.append(
            f"(category = ANY(${len(params)}::text[]) OR COALESCE(sub_category, '') = ANY(${len(params)}::text[]))"
        )
    if min_price is not None:
        params.append(min_price)
        conditions.append(f"price >= ${len(params)}")
    if max_price is not None:
        params.append(max_price)
        conditions.append(f"price <= ${len(params)}")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    offset = (page - 1) * page_size

    async with pool.acquire() as connection:
        total = await connection.fetchval(f"SELECT COUNT(*) FROM products {where_clause}", *params)
        query_params = [*params, page_size, offset]
        limit_index = len(params) + 1
        offset_index = len(params) + 2
        rows = await connection.fetch(
            f"""
            SELECT id, name, brand, category, sub_category, price, description, image_url
            FROM products
            {where_clause}
            ORDER BY created_at ASC, id ASC
            LIMIT ${limit_index} OFFSET ${offset_index}
            """,
            *query_params,
        )

    return [_record_to_dict(row) for row in rows], int(total or 0)


async def fetch_product_by_id(product_id: str) -> dict[str, Any] | None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        row = await connection.fetchrow(
            """
            SELECT id, name, brand, category, sub_category, price, description, image_url
            FROM products
            WHERE id = $1
            """,
            product_id,
        )
        if not row:
            return None
        skus = await connection.fetch(
            """
            SELECT id, properties, price, capacity_value, capacity_unit, unit_price, sku_positioning, suitable_scene, is_best_value
            FROM product_skus
            WHERE product_id = $1
            ORDER BY created_at ASC, id ASC
            """,
            product_id,
        )
        chunks = await connection.fetch(
            """
            SELECT chunk_type, content, source_table, source_id, source_metadata, topic, sentiment, rating, trust_level
            FROM product_knowledge_chunks
            WHERE product_id = $1
              AND is_active = TRUE
            ORDER BY created_at ASC, id ASC
            """,
            product_id,
        )

    data = _record_to_dict(row)
    data["attributes"] = {
        "brand": data.get("brand"),
        "sub_category": data.get("sub_category"),
        "skus": [_sku_to_dict(sku) for sku in skus],
        "rag_knowledge": _chunks_to_rag_knowledge(chunks),
    }
    return data


async def list_product_faqs(*, product_id: str) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, product_id, question, answer, created_at, updated_at
            FROM product_faqs
            WHERE product_id = $1
            ORDER BY created_at ASC, id ASC
            """,
            product_id,
        )
    return [dict(row) for row in rows]


async def fetch_products_by_ids_or_names(values: list[str]) -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    if not values:
        return []

    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, name, brand, category, sub_category, price, description, image_url
            FROM products
            WHERE id = ANY($1::text[])
               OR EXISTS (
                    SELECT 1
                    FROM unnest($1::text[]) AS query(value)
                    WHERE products.name ILIKE '%' || query.value || '%'
               )
            """,
            values,
        )

    by_id_or_name: dict[str, dict[str, Any]] = {}
    for row in rows:
        product = _record_to_dict(row)
        by_id_or_name[product["id"]] = product
        by_id_or_name[product["name"]] = product

    ordered: list[dict[str, Any]] = []
    for value in values:
        exact = by_id_or_name.get(value)
        if exact is not None and exact not in ordered:
            ordered.append(exact)
            continue
        fuzzy = next((product for product in by_id_or_name.values() if value in product.get("name", "")), None)
        if fuzzy is not None and fuzzy not in ordered:
            ordered.append(fuzzy)
    return ordered


async def fetch_product_image_url(product_id: str) -> str | None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        return await connection.fetchval(
            """
            SELECT image_url
            FROM products
            WHERE id = $1
            """,
            product_id,
        )


async def fetch_product_facets(
    *,
    query: str | None = None,
    category: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    excluded_terms: list[str] | None = None,
    brand: str | None = None,
    attributes: dict[str, Any] | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    products, sku_rows = await _fetch_facet_candidates(
        query=query,
        category=category,
        min_price=min_price,
        max_price=max_price,
        excluded_terms=excluded_terms,
        brand=brand,
        attributes=attributes,
        limit=limit,
    )
    facets = _build_facets(products=products, sku_rows=sku_rows)

    if not products and (min_price is not None or max_price is not None):
        relaxed_products, relaxed_skus = await _fetch_facet_candidates(
            query=query,
            category=category,
            min_price=None,
            max_price=None,
            excluded_terms=excluded_terms,
            brand=brand,
            attributes=attributes,
            limit=limit,
            order_by_price=True,
        )
        facets["unconstrained"] = _build_facets(products=relaxed_products, sku_rows=relaxed_skus)
    return facets


async def _fetch_facet_candidates(
    *,
    query: str | None,
    category: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    excluded_terms: list[str] | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
    limit: int,
    order_by_price: bool = False,
) -> tuple[list[dict[str, Any]], list[Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    where_clause, params = _facet_where_clause(
        query=query,
        category=category,
        min_price=min_price,
        max_price=max_price,
        excluded_terms=excluded_terms,
        brand=brand,
        attributes=attributes,
    )
    params.append(limit)
    limit_index = len(params)
    order_clause = "p.price ASC, p.created_at ASC, p.id ASC" if order_by_price else "p.created_at ASC, p.id ASC"
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            f"""
            SELECT p.id, p.name, p.brand, p.category, p.sub_category, p.price, p.description
            FROM products p
            {where_clause}
            ORDER BY {order_clause}
            LIMIT ${limit_index}
            """,
            *params,
        )
        product_ids = [row["id"] for row in rows]
        sku_rows = []
        if product_ids:
            sku_rows = await connection.fetch(
                """
                SELECT product_id, properties, price
                FROM product_skus
                WHERE product_id = ANY($1::text[])
                """,
                product_ids,
            )
    return [_record_to_dict(row) for row in rows], sku_rows


def _facet_where_clause(
    *,
    query: str | None,
    category: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    excluded_terms: list[str] | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
) -> tuple[str, list[Any]]:
    conditions: list[str] = []
    params: list[Any] = []

    if category:
        params.append(_category_filter_values(category))
        conditions.append(
            f"(p.category = ANY(${len(params)}::text[]) OR COALESCE(p.sub_category, '') = ANY(${len(params)}::text[]))"
        )
    if query:
        params.append(f"%{query.strip()}%")
        conditions.append(
            f"(p.name ILIKE ${len(params)} OR COALESCE(p.description, '') ILIKE ${len(params)} "
            f"OR p.category ILIKE ${len(params)} OR COALESCE(p.sub_category, '') ILIKE ${len(params)})"
        )
    if min_price is not None:
        params.append(min_price)
        conditions.append(f"p.price >= ${len(params)}")
    if max_price is not None:
        params.append(max_price)
        conditions.append(f"p.price <= ${len(params)}")
    if brand:
        params.append(str(brand))
        conditions.append(f"p.brand = ${len(params)}")
    for term in excluded_terms or []:
        text = str(term).strip()
        if not text:
            continue
        params.append(f"%{text}%")
        term_index = len(params)
        conditions.append(
            f"""
            p.name NOT ILIKE ${term_index}
            AND COALESCE(p.description, '') NOT ILIKE ${term_index}
            AND NOT EXISTS (
                SELECT 1
                FROM product_knowledge_chunks pcx
                WHERE pcx.product_id = p.id
                  AND pcx.content ILIKE ${term_index}
            )
            """
        )
    for key, value in (attributes or {}).items():
        if not str(key).strip() or value in (None, ""):
            continue
        params.append(str(key).strip())
        key_index = len(params)
        params.append(str(value).strip())
        value_index = len(params)
        conditions.append(
            f"""
            EXISTS (
                SELECT 1
                FROM product_skus ps_attr
                WHERE ps_attr.product_id = p.id
                  AND ps_attr.properties ->> ${key_index} = ${value_index}
            )
            """
        )

    return (f"WHERE {' AND '.join(conditions)}" if conditions else "", params)


def _record_to_dict(row: Any) -> dict[str, Any]:
    return dict(row)


def _category_filter_values(category: str) -> list[str]:
    normalized = category.strip()
    values = CATEGORY_ALIASES.get(normalized, [normalized])
    extra_aliases = {
        "\u773c\u971c": ["\u773c\u971c", "\u773c\u90e8\u62a4\u7406", "\u62a4\u80a4", "\u7f8e\u5986\u62a4\u80a4"],
        "\u7cbe\u534e": ["\u7cbe\u534e", "\u9762\u90e8\u7cbe\u534e", "\u62a4\u80a4", "\u7f8e\u5986\u62a4\u80a4"],
        "\u6d17\u9762\u5976": ["\u6d17\u9762\u5976", "\u6d01\u9762", "\u62a4\u80a4", "\u7f8e\u5986\u62a4\u80a4"],
    }
    return _unique_values([*values, *extra_aliases.get(normalized, [])])


def category_filter_values(category: str | None) -> list[str]:
    if not category:
        return []
    return _category_filter_values(category)


def _unique_values(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in result:
            result.append(text)
    return result


def _sku_to_dict(row: Any) -> dict[str, Any]:
    data = dict(row)
    properties = data.get("properties")
    if isinstance(properties, str):
        properties = json.loads(properties)
    return {
        "sku_id": data["id"],
        "properties": properties or {},
        "price": float(data["price"]),
        "capacity_value": float(data["capacity_value"]) if data.get("capacity_value") is not None else None,
        "capacity_unit": data.get("capacity_unit"),
        "unit_price": float(data["unit_price"]) if data.get("unit_price") is not None else None,
        "sku_positioning": data.get("sku_positioning"),
        "suitable_scene": data.get("suitable_scene"),
        "is_best_value": bool(data.get("is_best_value")),
    }


def _chunks_to_rag_knowledge(rows: list[Any]) -> dict[str, Any]:
    rag: dict[str, Any] = {
        "official_faq": [],
        "user_reviews": [],
        "product_profile": [],
        "review_summary": [],
        "sku_guide": [],
        "risk_notice": [],
    }
    for row in rows:
        chunk_type = row["chunk_type"]
        content = row["content"]
        parsed = _json_or_text(content)
        entry = {
            "content": parsed,
            "source_table": row.get("source_table"),
            "source_id": row.get("source_id"),
            "metadata": _json_or_text(row.get("source_metadata") or "{}"),
            "topic": row.get("topic"),
            "sentiment": row.get("sentiment"),
            "rating": float(row["rating"]) if row.get("rating") is not None else None,
            "trust_level": row.get("trust_level"),
        }
        if chunk_type == "marketing_description":
            rag["marketing_description"] = parsed if isinstance(parsed, str) else content
        elif chunk_type == "official_faq":
            rag["official_faq"].append(entry)
        elif chunk_type == "user_review":
            rag["user_reviews"].append(entry)
        elif chunk_type in {"product_profile", "review_summary", "sku_guide", "risk_notice"}:
            rag[chunk_type].append(entry)
    return rag


def _json_or_text(content: Any) -> Any:
    if not isinstance(content, str):
        return content
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return content


def _build_facets(*, products: list[dict[str, Any]], sku_rows: list[Any]) -> dict[str, Any]:
    prices = [float(product["price"]) for product in products if product.get("price") is not None]
    attributes: dict[str, dict[str, set[str]]] = {}
    for sku in sku_rows:
        data = sku if isinstance(sku, dict) else dict(sku)
        product_id = str(data.get("product_id") or "")
        properties = data.get("properties")
        if isinstance(properties, str):
            properties = json.loads(properties)
        if not isinstance(properties, dict):
            continue
        for key, value in properties.items():
            key_text = str(key).strip()
            value_text = str(value).strip()
            if not key_text or not value_text:
                continue
            attributes.setdefault(key_text, {}).setdefault(value_text, set()).add(product_id)

    return {
        "candidate_count": len(products),
        "price": {
            "min": min(prices) if prices else None,
            "max": max(prices) if prices else None,
            "buckets": _price_buckets(prices),
        },
        "brands": _top_counts(product.get("brand") for product in products),
        "categories": _top_counts(product.get("category") for product in products),
        "sub_categories": _top_counts(product.get("sub_category") for product in products),
        "attributes": {
            key: [
                {"value": value, "count": len(product_ids)}
                for value, product_ids in sorted(values.items(), key=lambda item: len(item[1]), reverse=True)[:5]
            ]
            for key, values in attributes.items()
        },
    }


def _top_counts(values: Any) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    for value in values:
        text = str(value or "").strip()
        if text:
            counts[text] = counts.get(text, 0) + 1
    return [
        {"value": value, "count": count}
        for value, count in sorted(counts.items(), key=lambda item: item[1], reverse=True)[:8]
    ]


def _price_buckets(prices: list[float]) -> list[dict[str, Any]]:
    if not prices:
        return []
    low = min(prices)
    high = max(prices)
    if low == high:
        return [{"label": f"{low:.0f} 元左右", "min_price": low, "max_price": high, "count": len(prices)}]
    step = max(1, (high - low) / 3)
    buckets = []
    for index in range(3):
        start = low + index * step
        end = high if index == 2 else low + (index + 1) * step
        count = len([price for price in prices if start <= price <= end])
        if count:
            buckets.append(
                {
                    "label": f"{start:.0f}-{end:.0f} 元",
                    "min_price": round(start, 2),
                    "max_price": round(end, 2),
                    "count": count,
                }
            )
    return buckets
