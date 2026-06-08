from ads_framework.config import Settings


def test_meta_ad_account_prefix(settings):
    # Adiciona o prefixo act_ quando ausente.
    assert settings.meta_ad_account == "act_998877"


def test_meta_ad_account_keeps_existing_prefix():
    s = Settings(_env_file=None, meta_ad_account_id="act_555")
    assert s.meta_ad_account == "act_555"


def test_google_customer_id_strips_hyphens(settings):
    assert settings.google_ads_customer_id_clean == "1234567890"


def test_google_ads_config_includes_login_cid():
    s = Settings(
        _env_file=None,
        google_ads_developer_token="dev",
        google_ads_login_customer_id="111-222-3333",
    )
    cfg = s.google_ads_config()
    assert cfg["login_customer_id"] == "1112223333"
    assert cfg["use_proto_plus"] is True


def test_lookback_default(settings):
    assert settings.ingest_lookback_days == 7
