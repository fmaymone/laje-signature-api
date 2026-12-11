"""Restauração transacional de blocos COPY de um pg_dump plain SQL (PostgreSQL)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy.engine import Engine

# Ordem topológica respeitando todas as FKs do schema.
RESTORE_TABLE_ORDER: tuple[str, ...] = (
    "public.users",
    "public.ingredients",
    "public.ingredient_stocks",
    "public.flavor_block_records",
    "public.block_links",
    "public.composition_graphs",
    "public.kitchen_layouts",
    "public.recipes",
    "public.services",
)

_ALLOWED_TABLES = frozenset(RESTORE_TABLE_ORDER)
_COPY_HEADER_RE = re.compile(
    r"^COPY\s+(public\.[a-z_]+)\s*\(([a-z0-9_,\s]+)\)\s+FROM\s+stdin;\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedCopyBlock:
    table: str
    columns: str
    data: str
    row_count: int


def parse_pg_dump_copy_blocks(sql_text: str) -> dict[str, ParsedCopyBlock]:
    """Extrai blocos `COPY public.<tabela> (...) FROM stdin;` até `\\.`."""
    blocks: dict[str, ParsedCopyBlock] = {}
    lines = [line.rstrip("\r") for line in sql_text.split("\n")]
    idx = 0
    total = len(lines)

    while idx < total:
        match = _COPY_HEADER_RE.match(lines[idx])
        if not match:
            idx += 1
            continue

        table = match.group(1).lower()
        columns = ", ".join(col.strip() for col in match.group(2).split(",") if col.strip())
        idx += 1
        data_lines: list[str] = []
        while idx < total and lines[idx] != r"\.":
            data_lines.append(lines[idx])
            idx += 1

        if idx >= total or lines[idx] != r"\.":
            raise ValueError(f"Bloco COPY sem terminador '\\.' para {table}.")

        if table in _ALLOWED_TABLES:
            payload = ("\n".join(data_lines) + "\n") if data_lines else ""
            blocks[table] = ParsedCopyBlock(
                table=table,
                columns=columns,
                data=payload,
                row_count=len(data_lines),
            )
        idx += 1

    if not blocks:
        raise ValueError("Nenhum bloco COPY válido encontrado no dump SQL.")
    return blocks


def restore_pg_dump_into_engine(target_engine: Engine, sql_text: str) -> dict[str, int]:
    """Trunca tabelas de domínio e carrega os blocos COPY em uma única transação."""
    if target_engine.dialect.name != "postgresql":
        raise RuntimeError("Restauração de pg_dump requer dialeto PostgreSQL.")

    blocks = parse_pg_dump_copy_blocks(sql_text)
    restored_counts: dict[str, int] = {}

    raw_conn = target_engine.raw_connection()
    try:
        driver_conn = getattr(raw_conn, "driver_connection", raw_conn)
        with driver_conn.cursor() as cur:
            truncate_list = ", ".join(reversed(RESTORE_TABLE_ORDER))
            cur.execute(f"TRUNCATE TABLE {truncate_list} RESTART IDENTITY CASCADE")

            for table in RESTORE_TABLE_ORDER:
                block = blocks.get(table)
                if block is None or block.row_count == 0:
                    restored_counts[table] = 0
                    continue

                copy_stmt = f"COPY {block.table} ({block.columns}) FROM STDIN"
                with cur.copy(copy_stmt) as copy:
                    copy.write(block.data)
                restored_counts[table] = block.row_count

        driver_conn.commit()
    except Exception:
        try:
            getattr(raw_conn, "driver_connection", raw_conn).rollback()
        except Exception:  # noqa: BLE001
            pass
        raise
    finally:
        raw_conn.close()

    return restored_counts
