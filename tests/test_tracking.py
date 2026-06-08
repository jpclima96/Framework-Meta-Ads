"""Testes da camada de tracking (hashing, payloads, dispatch) — sem rede."""

from __future__ import annotations

import hashlib

import httpx
import pytest

from ads_framework.tracking import google_conv, meta_capi
from ads_framework.tracking.schemas import ConversionEvent, UserData


def _event(**kwargs) -> ConversionEvent:
    base = dict(
        event_name="Purchase",
        event_id="evt-123",
        event_time=1_700_000_000,
        value=199.9,
        currency="BRL",
        user_data=UserData(email="Test@Example.com ", gclid="GCLID1"),
    )
    base.update(kwargs)
    return ConversionEvent(**base)


def test_meta_hash_normalizes_and_sha256():
    expected = hashlib.sha256(b"test@example.com").hexdigest()
    assert meta_capi._hash(" Test@Example.com ") == expected


def test_meta_build_user_data_hashes_email():
    data = meta_capi.build_user_data(UserData(email="Test@Example.com"))
    assert data["em"] == hashlib.sha256(b"test@example.com").hexdigest()


def test_meta_build_payload_includes_value_and_test_code(settings):
    settings = settings.model_copy(update={"meta_test_event_code": "TEST42"})
    payload = meta_capi.build_payload(_event(), settings)
    event = payload["data"][0]
    assert event["event_name"] == "Purchase"
    assert event["custom_data"]["value"] == 199.9
    assert event["custom_data"]["currency"] == "BRL"
    assert payload["test_event_code"] == "TEST42"


def test_meta_send_event_posts_to_graph(settings):
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        return httpx.Response(200, json={"events_received": 1})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    resp = meta_capi.send_event(_event(), settings=settings, client=client)
    assert resp["events_received"] == 1
    assert "PIXEL123/events" in captured["url"]


def test_ga4_payload_uses_gclid_as_client_id():
    payload = google_conv.build_payload(_event())
    assert payload["client_id"] == "GCLID1"
    assert payload["events"][0]["name"] == "purchase"
    assert payload["events"][0]["params"]["value"] == 199.9


def test_ga4_send_event_handles_204(settings):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(204)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    resp = google_conv.send_event(_event(), settings=settings, client=client)
    assert resp["status"] == 204


def test_meta_send_event_requires_credentials():
    from ads_framework.config import Settings

    with pytest.raises(ValueError):
        meta_capi.send_event(_event(), settings=Settings(_env_file=None))
