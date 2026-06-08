"""Carregamento centralizado de configuração e credenciais.

Tudo vem de variáveis de ambiente (ou de um arquivo .env em desenvolvimento),
nunca de valores hardcoded. Veja .env.example para a lista completa.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuração da aplicação carregada do ambiente / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- BigQuery ---
    gcp_project_id: str = ""
    bq_dataset: str = "ads_framework"
    bq_location: str = "US"
    google_application_credentials: str = ""

    # --- Google Ads ---
    google_ads_developer_token: str = ""
    google_ads_client_id: str = ""
    google_ads_client_secret: str = ""
    google_ads_refresh_token: str = ""
    google_ads_customer_id: str = ""
    google_ads_login_customer_id: str = ""

    # --- Meta Marketing API ---
    meta_access_token: str = ""
    meta_ad_account_id: str = ""
    meta_api_version: str = "v20.0"

    # --- Meta Conversions API ---
    meta_pixel_id: str = ""
    meta_capi_access_token: str = ""
    meta_test_event_code: str = ""

    # --- GA4 / Google tracking ---
    ga4_measurement_id: str = ""
    ga4_api_secret: str = ""

    # --- Modo de execução (demo vs produção) ---
    # data_source: de onde vêm os insights ("live" = APIs reais; "mock" = sintético).
    data_source: str = "live"
    # warehouse_backend: onde os dados são persistidos ("bigquery" ou "duckdb").
    warehouse_backend: str = "bigquery"
    # Caminho do arquivo DuckDB local (usado no modo demo).
    duckdb_path: str = "data/ads_framework.duckdb"
    # Quando True, o tracking não chama Meta/GA4: valida e loga localmente.
    tracking_dry_run: bool = False

    # --- Parâmetros do gerador de dados sintéticos (modo demo) ---
    mock_seed: int = 42
    mock_months: int = Field(default=12, ge=1, le=36)
    mock_currency: str = "BRL"

    # --- Geral ---
    ingest_lookback_days: int = Field(default=7, ge=1, le=90)
    log_level: str = "INFO"

    @property
    def meta_ad_account(self) -> str:
        """Garante o prefixo `act_` exigido pela Marketing API."""
        acc = self.meta_ad_account_id.strip()
        if acc and not acc.startswith("act_"):
            return f"act_{acc}"
        return acc

    @property
    def google_ads_customer_id_clean(self) -> str:
        """Customer ID sem hifens, como a API espera."""
        return self.google_ads_customer_id.replace("-", "").strip()

    def google_ads_config(self) -> dict:
        """Dict de configuração no formato esperado pela lib google-ads."""
        cfg = {
            "developer_token": self.google_ads_developer_token,
            "client_id": self.google_ads_client_id,
            "client_secret": self.google_ads_client_secret,
            "refresh_token": self.google_ads_refresh_token,
            "use_proto_plus": True,
        }
        login_cid = (self.google_ads_login_customer_id or "").replace("-", "").strip()
        if login_cid:
            cfg["login_customer_id"] = login_cid
        return cfg


@lru_cache
def get_settings() -> Settings:
    """Retorna uma instância única (cacheada) de Settings."""
    return Settings()
