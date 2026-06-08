"""Fixtures compartilhadas. Garante que os testes não dependam de .env real."""

from __future__ import annotations

import pytest

from ads_framework.config import Settings


@pytest.fixture
def settings() -> Settings:
    """Settings determinístico para testes (sem ler o .env do disco)."""
    return Settings(
        _env_file=None,
        gcp_project_id="test-project",
        bq_dataset="test_ds",
        google_ads_customer_id="123-456-7890",
        meta_ad_account_id="998877",
        meta_api_version="v20.0",
        meta_pixel_id="PIXEL123",
        meta_capi_access_token="CAPI_TOKEN",
        ga4_measurement_id="G-XXXX",
        ga4_api_secret="SECRET",
        ingest_lookback_days=7,
    )
