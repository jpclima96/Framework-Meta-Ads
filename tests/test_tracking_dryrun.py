"""Testa o modo dry-run do tracking: não chama HTTP e loga em raw_server_events."""

from __future__ import annotations

from fastapi.testclient import TestClient

from ads_framework.config import Settings
from ads_framework.tracking import app as app_module
from ads_framework.tracking import event_log
from ads_framework.warehouse import loader


def _settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        warehouse_backend="duckdb",
        duckdb_path=str(tmp_path / "track.duckdb"),
        tracking_dry_run=True,
    )


def _payload() -> dict:
    return {
        "event_name": "Purchase",
        "event_id": "evt-dry-1",
        "value": 150.0,
        "currency": "BRL",
        "user_data": {"email": "a@b.com", "gclid": "GCLID1"},
    }


def test_endpoint_dry_run_logs_and_skips_http(tmp_path, monkeypatch):
    s = _settings(tmp_path)
    monkeypatch.setattr(app_module, "get_settings", lambda: s)

    # Se chamasse a API real, isto explodiria — prova que o dry-run não chama.
    def _boom(*a, **k):
        raise AssertionError("não deveria chamar a API real em dry-run")

    monkeypatch.setattr(app_module.meta_capi, "send_event", _boom)
    monkeypatch.setattr(app_module.google_conv, "send_event", _boom)

    client = TestClient(app_module.app)
    resp = client.post("/events", json=_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert body["meta"]["dry_run"] is True
    assert body["ga4"]["dry_run"] is True

    df = loader.read_table(event_log.TABLE, settings=s)
    assert len(df) == 1
    assert df.iloc[0]["channel"] == "google"
    assert df.iloc[0]["event_id"] == "evt-dry-1"


def test_log_events_batch_replace_window_idempotent(tmp_path):
    from ads_framework.tracking.schemas import ConversionEvent, UserData

    s = _settings(tmp_path)
    events = [
        ConversionEvent(
            event_name="Purchase",
            event_id=f"e{i}",
            event_time=1_700_000_000,
            value=10.0,
            user_data=UserData(gclid=f"g{i}"),
        )
        for i in range(3)
    ]
    event_log.log_events(events, settings=s, replace_window=True)
    event_log.log_events(events, settings=s, replace_window=True)  # reprocessa
    df = loader.read_table(event_log.TABLE, settings=s)
    assert len(df) == 3  # não duplicou
