# Arquitetura

Framework de mensuração **end-to-end** para Google Ads + Meta Ads, focado em
uma conta/anunciante. Quatro camadas:

```
                +-------------------+      +-------------------+
   Google Ads ->|  Ingestão (EL)    |      |  Site / App       |
   Meta Ads  ->|  conectores py    |      |  (pixel + evento) |
                +---------+---------+      +---------+---------+
                          |                          |
                          v                          v
                 +--------+--------+        +---------+---------+
                 |   BigQuery      |        |  FastAPI tracking |
                 | raw -> staging  |<-------+  -> Meta CAPI     |
                 |  -> marts (dbt) |  (log) |  -> GA4 / Google  |
                 +--------+--------+        +-------------------+
                          |
                          v
                 +--------+--------+
                 |  Looker Studio  |
                 +-----------------+
```

## Camadas

### 1. Coleta (EL) — `src/ads_framework/connectors/`
- `google_ads.py`: GAQL → DataFrame (custo em micros convertido).
- `meta_ads.py`: Marketing API Insights → DataFrame (mesmo schema).
- Ambos devolvem o mesmo contrato de colunas para o warehouse.

### 2. Warehouse — `src/ads_framework/warehouse/bigquery_loader.py`
- Carga **idempotente** (delete da janela + insert). Reprocessar o mesmo
  período não duplica e ainda corrige conversões que chegam com atraso.
- Tabelas: `raw_google_ads`, `raw_meta_ads`, `raw_server_events`.

### 3. Modelagem — `dbt/`
- `staging/`: normaliza cada fonte para um schema comum.
- `intermediate/int_unified_spend`: une os canais.
- `marts/fct_campaign_daily` + `dim_campaign`: KPIs prontos (CPA, ROAS, CTR…).

### 4. Tracking server-side — `src/ads_framework/tracking/`
- `app.py` (FastAPI): `POST /events` recebe a conversão e despacha.
- `meta_capi.py`: hashing SHA-256 + Conversions API (dedupe via `event_id`).
- `google_conv.py`: GA4 Measurement Protocol.

## Orquestração
- `pipelines/daily_ingest.py` roda os conectores numa janela móvel.
- Agendado via GitHub Actions (`.github/workflows/daily-ingest.yml`).
- Após a ingestão, `dbt build` reconstrói as camadas.

## Princípios de design
- **Conectores devolvem DataFrames puros** (sem efeito colateral) → testáveis
  com mocks, sem rede (ver `tests/`).
- **Imports tardios** das libs pesadas (`google-ads`, `facebook-business`,
  `google-cloud-bigquery`) para o core e os testes não dependerem delas.
- **Schema comum** entre canais desde o staging → KPIs unificados.
- **Trocar o destino** (ex.: Postgres) = reescrever só `warehouse/`.
