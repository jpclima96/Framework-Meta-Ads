"""Fábrica de persistência: despacha para o backend configurado.

Permite que o pipeline e o tracking gravem dados sem saber se o destino é
BigQuery (produção) ou DuckDB (modo demo). Selecionado por
`settings.warehouse_backend`.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from ads_framework.config import Settings, get_settings


def load_dataframe(
    df: pd.DataFrame,
    table: str,
    start: date,
    end: date,
    settings: Settings | None = None,
    date_column: str = "date",
) -> int:
    """Carrega `df` na tabela `table` usando o backend configurado."""
    settings = settings or get_settings()
    backend = settings.warehouse_backend.lower()

    if backend == "duckdb":
        from ads_framework.warehouse import duckdb_loader

        return duckdb_loader.load_dataframe(
            df, table, start, end, settings=settings, date_column=date_column
        )
    if backend == "bigquery":
        from ads_framework.warehouse import bigquery_loader

        return bigquery_loader.load_dataframe(
            df, table, start, end, settings=settings, date_column=date_column
        )
    raise ValueError(f"warehouse_backend desconhecido: {settings.warehouse_backend!r}")


def append_dataframe(
    df: pd.DataFrame,
    table: str,
    settings: Settings | None = None,
) -> int:
    """Insere `df` em `table` sem apagar (append). Usado pelo log de eventos."""
    settings = settings or get_settings()
    backend = settings.warehouse_backend.lower()

    if backend == "duckdb":
        from ads_framework.warehouse import duckdb_loader

        return duckdb_loader.append_dataframe(df, table, settings=settings)
    if backend == "bigquery":
        from ads_framework.warehouse import bigquery_loader

        return bigquery_loader.append_dataframe(df, table, settings=settings)
    raise ValueError(f"warehouse_backend desconhecido: {settings.warehouse_backend!r}")


def query(sql: str, settings: Settings | None = None) -> pd.DataFrame:
    """Executa um SELECT e retorna um DataFrame (usado pelo dashboard).

    Implementado para o backend DuckDB (modo demo). Para BigQuery, leia via
    Looker Studio / cliente BigQuery diretamente.
    """
    settings = settings or get_settings()
    if settings.warehouse_backend.lower() != "duckdb":
        raise NotImplementedError(
            "query() está disponível apenas para o backend duckdb (modo demo)."
        )
    from ads_framework.warehouse import duckdb_loader

    con = duckdb_loader.connect(settings, read_only=True)
    try:
        return con.execute(sql).fetchdf()
    finally:
        con.close()


def read_table(table: str, settings: Settings | None = None) -> pd.DataFrame:
    """Lê uma tabela inteira como DataFrame (DuckDB)."""
    return query(f'SELECT * FROM "{table}"', settings=settings)
