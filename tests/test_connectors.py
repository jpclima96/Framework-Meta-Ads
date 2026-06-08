"""Testes dos conectores usando mocks — não tocam a rede."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

from ads_framework.connectors import google_ads, meta_ads


# --------------------------- Google Ads -----------------------------------
def _fake_google_row():
    return SimpleNamespace(
        segments=SimpleNamespace(date="2026-06-01"),
        customer=SimpleNamespace(id=1234567890),
        campaign=SimpleNamespace(id=11, name="Camp A"),
        ad_group=SimpleNamespace(id=22, name="AG A"),
        ad_group_ad=SimpleNamespace(ad=SimpleNamespace(id=33)),
        metrics=SimpleNamespace(
            impressions=1000,
            clicks=50,
            cost_micros=25_000_000,  # = 25.0
            conversions=5.0,
            conversions_value=500.0,
        ),
    )


def test_google_rows_to_dataframe_converts_micros():
    df = google_ads._rows_to_dataframe([_fake_google_row()], account_id="1234567890")
    assert list(df.columns) == google_ads.RAW_COLUMNS
    row = df.iloc[0]
    assert row["cost"] == 25.0
    assert row["campaign_id"] == "11"
    assert row["impressions"] == 1000


def test_google_fetch_insights_with_mock_client(settings):
    batch = SimpleNamespace(results=[_fake_google_row()])
    service = SimpleNamespace(search_stream=lambda customer_id, query: [batch])
    client = SimpleNamespace(get_service=lambda name: service)

    df = google_ads.fetch_insights(
        date(2026, 6, 1), date(2026, 6, 1), settings=settings, client=client
    )
    assert len(df) == 1
    assert df.iloc[0]["conversion_value"] == 500.0


# ------------------------------ Meta --------------------------------------
def test_meta_sum_actions_filters_conversion_types():
    actions = [
        {"action_type": "purchase", "value": "3"},
        {"action_type": "link_click", "value": "99"},  # ignorado
        {"action_type": "lead", "value": "2"},
    ]
    assert meta_ads._sum_actions(actions) == 5.0


def test_meta_records_to_dataframe():
    records = [
        {
            "date_start": "2026-06-01",
            "campaign_id": "c1",
            "campaign_name": "Camp",
            "adset_id": "a1",
            "adset_name": "Set",
            "ad_id": "ad1",
            "ad_name": "Ad",
            "impressions": "2000",
            "clicks": "80",
            "spend": "40.5",
            "actions": [{"action_type": "purchase", "value": "4"}],
            "action_values": [{"action_type": "purchase", "value": "400"}],
        }
    ]
    df = meta_ads._records_to_dataframe(records, account_id="act_1")
    assert list(df.columns) == meta_ads.RAW_COLUMNS
    row = df.iloc[0]
    assert row["spend"] == 40.5
    assert row["conversions"] == 4.0
    assert row["conversion_value"] == 400.0


def test_meta_fetch_insights_with_mock_account(settings):
    records = [
        {
            "date_start": "2026-06-01",
            "campaign_id": "c1",
            "impressions": "10",
            "clicks": "1",
            "spend": "2",
        }
    ]
    account = SimpleNamespace(get_insights=lambda fields, params: records)
    df = meta_ads.fetch_insights(
        date(2026, 6, 1), date(2026, 6, 1), settings=settings, account=account
    )
    assert len(df) == 1
    assert df.iloc[0]["channel" if "channel" in df.columns else "campaign_id"] == "c1"
