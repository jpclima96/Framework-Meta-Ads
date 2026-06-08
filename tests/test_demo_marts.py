"""Testa o builder de marts em processo (paridade com o dbt, sem subprocess)."""

from __future__ import annotations

from datetime import date

from ads_framework.mock import generator as mock_generator
from ads_framework.warehouse import demo_marts, loader


def _seed(settings):
    """Carrega raw sintético (janela curta) num DuckDB temporário."""
    start, end = date(2026, 5, 1), date(2026, 5, 10)
    for channel, table in (("google", "raw_google_ads"), ("meta", "raw_meta_ads")):
        df = mock_generator.fetch_insights(start, end, settings=settings, channel=channel)
        loader.load_dataframe(df, table, start, end, settings=settings)


def _settings(settings, tmp_path):
    return settings.model_copy(
        update={
            "warehouse_backend": "duckdb",
            "duckdb_path": str(tmp_path / "marts.duckdb"),
        }
    )


def test_build_marts_creates_campaign_fact(settings, tmp_path):
    s = _settings(settings, tmp_path)
    _seed(s)
    demo_marts.build_marts(s)

    fct = loader.read_table("fct_campaign_daily", settings=s)
    assert not fct.empty
    for col in ("cpc", "ctr", "cpm", "cpa", "roas", "channel", "spend"):
        assert col in fct.columns
    assert set(fct["channel"].unique()) <= {"google", "meta"}
    assert (fct["spend"] >= 0).all()


def test_build_marts_dim_campaign_unique(settings, tmp_path):
    s = _settings(settings, tmp_path)
    _seed(s)
    demo_marts.build_marts(s)

    dim = loader.read_table("dim_campaign", settings=s)
    assert dim["campaign_id"].is_unique
    assert dim["campaign_name"].notna().all()


def test_build_marts_is_idempotent(settings, tmp_path):
    s = _settings(settings, tmp_path)
    _seed(s)
    demo_marts.build_marts(s)
    n1 = loader.query("select count(*) c from fct_campaign_daily", settings=s)["c"].iloc[0]
    demo_marts.build_marts(s)  # create or replace → não duplica
    n2 = loader.query("select count(*) c from fct_campaign_daily", settings=s)["c"].iloc[0]
    assert n1 == n2
