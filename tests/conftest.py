from __future__ import annotations

import os
from pathlib import Path

import psycopg
import pytest

from pdp_rag_eval import law

TEXT = Path(__file__).parents[1] / "data" / "uu-27-2022.txt"
TEST_URL = os.environ.get("PDP_TEST_DATABASE_URL", "postgresql://pdp:pdp@127.0.0.1:5434/pdp_test")


@pytest.fixture(scope="session")
def pasals() -> list[law.Pasal]:
    return law.load(TEXT)


@pytest.fixture(scope="session")
def pg_url() -> str:
    try:
        psycopg.connect(TEST_URL, connect_timeout=3).close()
    except psycopg.OperationalError as exc:
        # CI sets PDP_REQUIRE_POSTGRES=1, so a broken service fails instead of skipping.
        if os.environ.get("PDP_REQUIRE_POSTGRES") == "1":
            raise
        pytest.skip(f"no Postgres at {TEST_URL} (run `make db`): {exc}")
    return TEST_URL


@pytest.fixture
def empty_db(pg_url: str) -> str:
    with psycopg.connect(pg_url) as conn:
        conn.execute("drop table if exists chunks")
    return pg_url
