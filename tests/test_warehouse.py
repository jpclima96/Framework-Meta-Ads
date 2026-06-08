"""Testes do warehouse local (DuckDB) e da fábrica de loader."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from ads_framework.warehouse import duckdb_loader, loader


def _settings(settings, tmp_path):
    return settings.model_copy(
        update={
            "warehouse_backend": "duckdb",
            "duckdb_path": str(tmp_path / "t.duckdb"),
        }
    )


def _df():
    return pd.DataFrame(
        {"date": ["2026-06-01", "2026-06-02"], "channel": ["g", "m"], "v": [10, 20]}
    )


def test_load_is_idempotent(settings, tmp_path):
    s = _settings(settings, tmp_path)
    win = (date(2026, 6, 1), date(2026, 6, 2))
    duckdb_loader.load_dataframe(_df(), "raw_x", *win, settings=s)
    duckdb_loader.load_dataframe(_df(), "raw_x", *win, settings=s)  # reprocessa
    out = loader.read_table("raw_x", settings=s)
    assert len(out) == 2  # não duplicou


def test_append_accumulates(settings, tmp_path):
    s = _settings(settings, tmp_path)
    duckdb_loader.append_dataframe(_df(), "raw_y", settings=s)
    duckdb_loader.append_dataframe(_df(), "raw_y", settings=s)
    out = loader.read_table("raw_y", settings=s)
    assert len(out) == 4  # append acumula


def test_factory_dispatches_to_duckdb(settings, tmp_path):
    s = _settings(settings, tmp_path)
    n = loader.load_dataframe(_df(), "raw_z", date(2026, 6, 1), date(2026, 6, 2), settings=s)
    assert n == 2
    assert loader.query('select count(*) as c from "raw_z"', settings=s)["c"].iloc[0] == 2


def test_query_unsupported_for_bigquery(settings):
    s = settings.model_copy(update={"warehouse_backend": "bigquery"})
    with pytest.raises(NotImplementedError):
        loader.query("select 1", settings=s)


def test_factory_unknown_backend_raises(settings):
    s = settings.model_copy(update={"warehouse_backend": "snowflake"})
    with pytest.raises(ValueError):
        loader.load_dataframe(_df(), "t", date(2026, 6, 1), date(2026, 6, 2), settings=s)
