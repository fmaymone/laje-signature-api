"""Testes do parser e proteção de restauração de dump SQL."""

from __future__ import annotations

from fastapi.testclient import TestClient

from api.main import app
from api.routes import admin_restore
from app.db.restore_pgdump import parse_pg_dump_copy_blocks

SAMPLE_DUMP = """-- PostgreSQL database dump
COPY public.users (id, email) FROM stdin;
00000000-0000-0000-0000-000000000001\tchef@laje.com
\\.

COPY public.recipes (id, title) FROM stdin;
\\.
"""


def test_parse_pg_dump_copy_blocks_extracts_rows_and_empty_tables() -> None:
    blocks = parse_pg_dump_copy_blocks(SAMPLE_DUMP)
    assert blocks["public.users"].row_count == 1
    assert blocks["public.users"].columns == "id, email"
    assert "chef@laje.com" in blocks["public.users"].data
    assert blocks["public.recipes"].row_count == 0
    assert blocks["public.recipes"].data == ""


def test_admin_restore_returns_404_without_token_configured(monkeypatch) -> None:
    monkeypatch.delenv("RESTORE_TOKEN", raising=False)
    app.include_router(admin_restore.router)
    with TestClient(app) as client:
        res = client.post("/api/admin/restore-pgdump", content=SAMPLE_DUMP)
        assert res.status_code == 404


def test_admin_restore_rejects_wrong_header_token(monkeypatch) -> None:
    monkeypatch.setenv("RESTORE_TOKEN", "a" * 40)
    app.include_router(admin_restore.router)
    with TestClient(app) as client:
        res = client.post(
            "/api/admin/restore-pgdump",
            content=SAMPLE_DUMP,
            headers={"X-Restore-Token": "wrong"},
        )
        assert res.status_code == 403
