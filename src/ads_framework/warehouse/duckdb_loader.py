"""Carga idempotente de DataFrames em um arquivo DuckDB local.

Espelha a assinatura e a estratégia de `bigquery_loader.load_dataframe`
(delete da janela + insert), mas escreve num arquivo `.duckdb` local — sem
nuvem. É o backend usado pelo modo demo.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

from ads_framework.config import Settings, get_settings

logger = logging.getLogger(__name__)


def connect(settings: Settings | None = None, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Abre (criando o diretório se preciso) uma conexão com o arquivo DuckDB."""
    settings = settings or get_settings()
    path = Path(settings.duckdb_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path), read_only=read_only)


def load_dataframe(
    df: pd.DataFrame,
    table: str,
    start: date,
    end: date,
    settings: Settings | None = None,
    con: duckdb.DuckDBPyConnection | None = None,
    date_column: str = "date",
) -> int:
    """Carrega `df` na tabela `table`, substituindo a janela [start, end].

    Idempotente: reprocessar o mesmo período não duplica linhas.
    """
    settings = settings or get_settings()

    if df.empty:
        logger.warning("DataFrame vazio para %s; nada a carregar.", table)
        return 0

    owns_con = con is None
    con = con or connect(settings)
    try:
        con.register("incoming", df)
        # Cria a tabela (vazia) a partir do schema do DataFrame, se não existir.
        con.execute(
            f'CREATE TABLE IF NOT EXISTS "{table}" AS SELECT * FROM incoming WHERE 1=0'
        )
        # Apaga a janela existente (datas em ISO comparam corretamente como texto).
        con.execute(
            f'DELETE FROM "{table}" WHERE {date_column} BETWEEN ? AND ?',
            [start.isoformat(), end.isoformat()],
        )
        con.execute(f'INSERT INTO "{table}" SELECT * FROM incoming')
        con.unregister("incoming")
    finally:
        if owns_con:
            con.close()

    logger.info("DuckDB: carregadas %d linhas em %s", len(df), table)
    return len(df)


def append_dataframe(
    df: pd.DataFrame,
    table: str,
    settings: Settings | None = None,
    con: duckdb.DuckDBPyConnection | None = None,
) -> int:
    """Insere `df` em `table` sem apagar nada (append puro). Cria a tabela se preciso."""
    settings = settings or get_settings()
    if df.empty:
        return 0

    owns_con = con is None
    con = con or connect(settings)
    try:
        con.register("incoming", df)
        con.execute(
            f'CREATE TABLE IF NOT EXISTS "{table}" AS SELECT * FROM incoming WHERE 1=0'
        )
        con.execute(f'INSERT INTO "{table}" SELECT * FROM incoming')
        con.unregister("incoming")
    finally:
        if owns_con:
            con.close()
    return len(df)
