"""Carga idempotente de DataFrames em tabelas do BigQuery.

Estratégia: "delete + insert" por janela de datas. Ao reprocessar o intervalo
[start, end], as linhas existentes daquele intervalo na tabela são apagadas
antes da inserção. Assim, rodar a ingestão duas vezes para o mesmo período
NÃO duplica dados (idempotência), e ainda corrige números que a plataforma
tenha ajustado retroativamente (conversões costumam atrasar).
"""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd

from ads_framework.config import Settings, get_settings

logger = logging.getLogger(__name__)


def _build_client(settings: Settings):
    """Cria o client do BigQuery. Import tardio para facilitar testes."""
    from google.cloud import bigquery

    return bigquery.Client(project=settings.gcp_project_id or None)


def _ensure_dataset(client, settings: Settings) -> None:
    from google.cloud import bigquery
    from google.cloud.exceptions import NotFound

    dataset_ref = f"{client.project}.{settings.bq_dataset}"
    try:
        client.get_dataset(dataset_ref)
    except NotFound:
        dataset = bigquery.Dataset(dataset_ref)
        dataset.location = settings.bq_location
        client.create_dataset(dataset, exists_ok=True)
        logger.info("Dataset criado: %s", dataset_ref)


def load_dataframe(
    df: pd.DataFrame,
    table: str,
    start: date,
    end: date,
    settings: Settings | None = None,
    client=None,
    date_column: str = "date",
) -> int:
    """Carrega `df` na tabela `table`, substituindo a janela [start, end].

    Args:
        df: dados a carregar (deve conter `date_column`).
        table: nome da tabela (sem o dataset), ex. "raw_google_ads".
        start: início da janela reprocessada (inclusive).
        end: fim da janela reprocessada (inclusive).
        settings: configuração; usa get_settings() se None.
        client: bigquery.Client injetável (testes).
        date_column: coluna usada para delimitar a janela.

    Returns:
        Número de linhas carregadas.
    """
    settings = settings or get_settings()

    if df.empty:
        logger.warning("DataFrame vazio para %s; nada a carregar.", table)
        return 0

    from google.cloud import bigquery

    client = client or _build_client(settings)
    _ensure_dataset(client, settings)

    table_id = f"{client.project}.{settings.bq_dataset}.{table}"

    # 1) Apaga a janela existente (idempotência). DELETE em tabela inexistente
    #    falha, então ignoramos o erro na primeira carga.
    delete_sql = (
        f"DELETE FROM `{table_id}` "
        f"WHERE {date_column} BETWEEN @start AND @end"
    )
    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("start", "DATE", start),
            bigquery.ScalarQueryParameter("end", "DATE", end),
        ]
    )
    try:
        client.query(delete_sql, job_config=job_config).result()
    except Exception as exc:  # noqa: BLE001 — tabela ainda não existe na 1ª carga
        logger.debug("DELETE ignorado (tabela nova?): %s", exc)

    # 2) Insere as novas linhas, criando a tabela se necessário.
    load_config = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        autodetect=True,
    )
    load_job = client.load_table_from_dataframe(df, table_id, job_config=load_config)
    load_job.result()

    logger.info("Carregadas %d linhas em %s", len(df), table_id)
    return len(df)


def append_dataframe(
    df: pd.DataFrame,
    table: str,
    settings: Settings | None = None,
    client=None,
) -> int:
    """Insere `df` em `table` sem apagar (append). Cria a tabela se necessário."""
    settings = settings or get_settings()
    if df.empty:
        return 0

    from google.cloud import bigquery

    client = client or _build_client(settings)
    _ensure_dataset(client, settings)
    table_id = f"{client.project}.{settings.bq_dataset}.{table}"

    load_config = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        autodetect=True,
    )
    client.load_table_from_dataframe(df, table_id, job_config=load_config).result()
    logger.info("Append de %d linhas em %s", len(df), table_id)
    return len(df)
