# Framework-Meta-Ads

Framework de mensuração **end-to-end** para **Google Ads + Meta Ads**: coleta de
dados, modelagem com KPIs unificados, rastreamento server-side de conversões e
base pronta para dashboards.

## O que ele faz

```
Google Ads ─┐                                  ┌─ Meta CAPI
Meta Ads  ──┤→ BigQuery (raw → dbt → marts) →  │
            │            ▲                      └─ GA4 / Google
Site/App ───┘   FastAPI tracking ──────────────┘
                          ↓
                   Looker Studio
```

1. **Coleta** — conectores Python puxam métricas diárias (gasto, cliques,
   conversões) de Google e Meta para o BigQuery, de forma idempotente.
2. **Modelagem (dbt)** — normaliza os dois canais num schema comum e calcula
   KPIs (CPA, ROAS, CTR, CPC, CPM) em `fct_campaign_daily`.
3. **Tracking server-side** — API FastAPI envia conversões para Meta CAPI e GA4
   com hashing de PII e deduplicação.
4. **Visualização** — `fct_campaign_daily` conecta direto no Looker Studio.

## Estrutura

```
src/ads_framework/
├── config.py            # credenciais via env (.env)
├── connectors/          # google_ads.py, meta_ads.py
├── warehouse/           # bigquery_loader.py (carga idempotente)
├── pipelines/           # daily_ingest.py (orquestração)
└── tracking/            # app.py + meta_capi.py + google_conv.py
dbt/models/              # staging → intermediate → marts
docs/                    # arquitetura, setup, metodologia de mensuração
tests/                   # pytest (sem rede, via mocks)
```

## Começando

```bash
pip install -e ".[dev,dbt]"
cp .env.example .env          # preencha as credenciais
ads-ingest                    # coleta → BigQuery
cd dbt && dbt build           # modelagem + KPIs
uvicorn ads_framework.tracking.app:app --reload   # API de tracking
```

Veja **[docs/setup.md](docs/setup.md)** para obter as credenciais,
**[docs/architecture.md](docs/architecture.md)** para a arquitetura e
**[docs/measurement-methodology.md](docs/measurement-methodology.md)** para a
metodologia (KPIs, nomenclatura, atribuição).

## Status

| Fase | Entrega | Estado |
|---|---|---|
| 0 | Fundação (config, CI, deps) | ✅ |
| 1 | Ingestão Google + Meta → BigQuery | ✅ |
| 2 | Modelagem dbt + KPIs unificados | ✅ |
| 3 | Tracking server-side (CAPI + GA4) | ✅ |
| 4 | Dashboard Looker Studio + cron | 🔜 conectar à conta real |
