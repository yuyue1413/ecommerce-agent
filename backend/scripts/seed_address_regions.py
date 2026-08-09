#!/usr/bin/env python3
import argparse
import asyncio
import json
import ssl
import sys
import urllib.request
from pathlib import Path
from typing import Any

import asyncpg

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings  # noqa: E402

try:
    import certifi
except ImportError:  # pragma: no cover - certifi is installed through httpx in normal backend envs.
    certifi = None


DATA_VERSION = "8.5.8"
DATA_BASE_URL = f"https://unpkg.com/province-city-china@{DATA_VERSION}/dist"
DATA_FILES = ("province.json", "city.json", "area.json", "town.json")
EXCLUDED_PROVINCES = {"71", "81", "82"}
DIRECT_CITY_PROVINCES = {"11", "12", "31", "50"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed address_regions from pinned China administrative division data.")
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=None,
        help="Optional directory containing province.json, city.json, area.json, and town.json.",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Truncate address_regions before importing. This cascades to user_addresses.",
    )
    return parser.parse_args()


def load_dataset(source_dir: Path | None) -> dict[str, list[dict[str, Any]]]:
    dataset = {}
    for file_name in DATA_FILES:
        if source_dir is None:
            with urllib.request.urlopen(f"{DATA_BASE_URL}/{file_name}", timeout=30, context=_ssl_context()) as response:
                dataset[file_name] = json.load(response)
        else:
            with (source_dir / file_name).open(encoding="utf-8") as handle:
                dataset[file_name] = json.load(handle)
    return dataset


def _ssl_context() -> ssl.SSLContext | None:
    if certifi is None:
        return None
    return ssl.create_default_context(cafile=certifi.where())


def build_rows(dataset: dict[str, list[dict[str, Any]]]) -> list[tuple[str, str | None, str, str, int, bool]]:
    provinces = [item for item in dataset["province.json"] if item["province"] not in EXCLUDED_PROVINCES]
    cities = [item for item in dataset["city.json"] if item["province"] not in EXCLUDED_PROVINCES]
    areas = [item for item in dataset["area.json"] if item["province"] not in EXCLUDED_PROVINCES]
    towns = [item for item in dataset["town.json"] if item["province"] not in EXCLUDED_PROVINCES]

    town_parent_codes = {item["code"] for item in towns}
    province_names = {item["code"]: item["name"] for item in provinces}
    city_rows: dict[str, dict[str, str]] = {item["code"]: item for item in cities}

    for area in areas:
        city_code = _city_code(area)
        if city_code not in city_rows:
            city_rows[city_code] = {
                "code": city_code,
                "name": _synthetic_city_name(province_names.get(_province_code(area), ""), area),
                "province": area["province"],
                "city": area["city"],
            }

    active_area_codes = set(town_parent_codes)
    active_city_codes = {_city_code(area) for area in areas if area["code"] in active_area_codes}
    active_province_codes = {
        f"{city['province']}0000" for city in city_rows.values() if city["code"] in active_city_codes
    }

    rows: list[tuple[str, str | None, str, str, int, bool]] = []
    rows.extend(
        (
            item["code"],
            None,
            "province",
            item["name"],
            sort_order,
            item["code"] in active_province_codes,
        )
        for sort_order, item in enumerate(sorted(provinces, key=lambda row: row["code"]), start=1)
    )
    rows.extend(
        (
            item["code"],
            f"{item['province']}0000",
            "city",
            item["name"],
            sort_order,
            item["code"] in active_city_codes,
        )
        for sort_order, item in enumerate(sorted(city_rows.values(), key=lambda row: row["code"]), start=1)
    )
    rows.extend(
        (
            item["code"],
            _city_code(item),
            "district",
            item["name"],
            sort_order,
            item["code"] in active_area_codes,
        )
        for sort_order, item in enumerate(sorted(areas, key=lambda row: row["code"]), start=1)
    )
    rows.extend(
        (
            _street_code(item),
            item["code"],
            "street",
            item["name"],
            sort_order,
            True,
        )
        for sort_order, item in enumerate(sorted(towns, key=lambda row: (row["code"], row["town"])), start=1)
    )
    return rows


async def seed(rows: list[tuple[str, str | None, str, str, int, bool]], *, replace: bool) -> None:
    settings = get_settings()
    connection = await asyncpg.connect(dsn=settings.database_url)
    try:
        async with connection.transaction():
            if replace:
                await connection.execute("TRUNCATE address_regions RESTART IDENTITY CASCADE")
            await connection.executemany(
                """
                INSERT INTO address_regions (code, parent_code, level, name, sort_order, is_active)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (code) DO UPDATE
                SET parent_code = EXCLUDED.parent_code,
                    level = EXCLUDED.level,
                    name = EXCLUDED.name,
                    sort_order = EXCLUDED.sort_order,
                    is_active = EXCLUDED.is_active,
                    updated_at = NOW()
                """,
                rows,
            )
    finally:
        await connection.close()


def _province_code(row: dict[str, str]) -> str:
    return f"{row['province']}0000"


def _city_code(row: dict[str, str]) -> str:
    return f"{row['province']}{row['city']}00"


def _street_code(row: dict[str, str]) -> str:
    return f"{row['code']}{row['town']}"


def _synthetic_city_name(province_name: str, area: dict[str, str]) -> str:
    if area["province"] in DIRECT_CITY_PROVINCES:
        return province_name
    if area["city"] == "90":
        return "省直辖县级行政区划"
    return f"{province_name}直辖区划"


async def main() -> None:
    args = parse_args()
    dataset = load_dataset(args.source_dir)
    rows = build_rows(dataset)
    await seed(rows, replace=args.replace)
    active_count = sum(1 for row in rows if row[5])
    print(f"Seeded {len(rows)} address_regions ({active_count} active) from province-city-china@{DATA_VERSION}.")


if __name__ == "__main__":
    asyncio.run(main())
