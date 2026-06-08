"""Testes do pipeline de ingestão com conectores e loader mockados."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from ads_framework.pipelines import daily_ingest


def test_default_window_is_lookback_ending_yesterday(settings):
    start, end = daily_ingest._default_window(settings)
    assert end == date.today() - timedelta(days=1)
    assert (end - start).days == settings.ingest_lookback_days - 1


def test_run_dispatches_both_sources(monkeypatch, settings):
    calls = []

    def fake_google(start, end, settings=None):
        return pd.DataFrame({"date": [start]})

    def fake_meta(start, end, settings=None):
        return pd.DataFrame({"date": [start]})

    def fake_load(df, table, start, end, settings=None):
        calls.append(table)
        return len(df)

    monkeypatch.setattr(daily_ingest.google_ads, "fetch_insights", fake_google)
    monkeypatch.setattr(daily_ingest.meta_ads, "fetch_insights", fake_meta)
    monkeypatch.setattr(daily_ingest, "load_dataframe", fake_load)

    result = daily_ingest.run(
        start=date(2026, 6, 1), end=date(2026, 6, 1), settings=settings
    )
    assert result == {"google_ads": 1, "meta_ads": 1}
    assert set(calls) == {"raw_google_ads", "raw_meta_ads"}


def test_run_single_source(monkeypatch, settings):
    monkeypatch.setattr(
        daily_ingest.google_ads,
        "fetch_insights",
        lambda *a, **k: pd.DataFrame({"date": [date(2026, 6, 1)]}),
    )
    monkeypatch.setattr(daily_ingest, "load_dataframe", lambda *a, **k: 1)

    result = daily_ingest.run(
        start=date(2026, 6, 1),
        end=date(2026, 6, 1),
        source="google",
        settings=settings,
    )
    assert result == {"google_ads": 1}
