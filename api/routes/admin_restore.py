"""Endpoint administrativo de manutenção para restaurar dump SQL (ativo apenas com RESTORE_TOKEN)."""

from __future__ import annotations

import hmac
import os

from fastapi import APIRouter, Header, HTTPException, Request, status

import app.db.session as db_session
from app.db.restore_pgdump import restore_pg_dump_into_engine

router = APIRouter(prefix="/api/admin", tags=["admin-maintenance"], include_in_schema=False)

_MIN_TOKEN_LEN = 32


@router.post("/restore-pgdump")
async def restore_pgdump(
    request: Request,
    x_restore_token: str | None = Header(default=None, alias="X-Restore-Token"),
) -> dict:
    expected = os.getenv("RESTORE_TOKEN", "").strip()
    if len(expected) < _MIN_TOKEN_LEN:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found.")

    provided = (x_restore_token or "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token inválido.")

    raw_bytes = await request.body()
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corpo SQL vazio.",
        )

    try:
        sql_text = raw_bytes.decode("utf-8")
        counts = restore_pg_dump_into_engine(db_session.engine, sql_text)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return {"status": "ok", "restored": counts}
