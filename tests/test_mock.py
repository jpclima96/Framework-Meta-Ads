"""Testes do gerador de dados sintéticos."""

from __future__ import annotations

from datetime import date

from ads_framework.connectors.google_ads import RAW_COLUMNS as GOOGLE_COLUMNS
from ads_framework.connectors.meta_ads import RAW_COLUMNS as META_COLUMNS
from ads_framework.mock import events as mock_events
from ads_framework.mock import generator as mock_generator

START = date(2026, 5, 1)
END = date(2026, 5, 14)


def test_google_schema_matches_connector(settings):
    df = mock_generator.fetch_insights(START, END, settings=settings, channel="google")
    assert list(df.columns) == GOOGLE_COLUMNS
    assert not df.empty


def test_meta_schema_matches_connector(settings):
    df = mock_generator.fetch_insights(START, END, settings=settings, channel="meta")
    assert list(df.columns) == META_COLUMNS
    assert not df.empty


def test_generation_is_deterministic(settings):
    a = mock_generator.fetch_insights(START, END, settings=settings, channel="google")
    b = mock_generator.fetch_insights(START, END, settings=settings, channel="google")
    assert a.equals(b)


def test_kpis_in_realistic_ranges(settings):
    df = mock_generator.fetch_insights(START, END, settings=settings, channel="google")
    ctr = df["clicks"].sum() / df["impressions"].sum()
    assert 0 < ctr < 0.15  # CTR plausível
    assert (df["clicks"] <= df["impressions"]).all()
    assert df["cost"].sum() > 0
    assert (df["conversions"] >= 0).all()


def test_unknown_channel_raises(settings):
    import pytest

    with pytest.raises(ValueError):
        mock_generator.fetch_insights(START, END, settings=settings, channel="tiktok")


def test_events_respect_counts_by_channel(settings):
    counts = {"google": 5, "meta": 3}
    events = mock_events.generate_events(
        days=30, counts_by_channel=counts, settings=settings
    )
    assert len(events) == 8
    google = [e for e in events if e.user_data.gclid]
    meta = [e for e in events if e.user_data.fbc]
    assert len(google) == 5
    assert len(meta) == 3
    # event_id único
    assert len({e.event_id for e in events}) == 8


def test_capture_targets_below_platform(settings):
    targets = mock_events.capture_targets({"google": 1000, "meta": 500}, settings=settings)
    assert 0 < targets["google"] < 1000
    assert 0 < targets["meta"] < 500
