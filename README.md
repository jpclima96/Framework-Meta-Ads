# Framework-Meta-Ads

Framework de mensuração **end-to-end** para **Google Ads + Meta Ads**: coleta de
dados, modelagem com KPIs unificados, rastreamento server-side de conversões e
dashboard. Roda **100% offline com dados sintéticos** (modo demo) ou com dados
reais (BigQuery + APIs).

## 🚀 Demo rápido (sem credenciais)

```bash
pip install -e ".[dev,demo]"
ads-demo                                                   # gera dados → DuckDB → dbt
streamlit run src/ads_framework/dashboard/streamlit_app.py # dashboard
```

O `ads-demo` gera dados sintéticos realistas, carrega num **DuckDB** local e roda
o **mesmo dbt** da produção — os KPIs são de fato calculados, não hardcoded.
Detalhes em **[docs/demo.md](docs/demo.md)**.

![Preview do dashboard](docs/img/dashboard_preview.png)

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
├── config.py            # credenciais + modo (live/mock, bigquery/duckdb)
├── connectors/          # google_ads.py, meta_ads.py (APIs reais)
├── mock/                # generator.py, events.py (dados sintéticos do demo)
├── warehouse/           # loader (fábrica) + bigquery_loader + duckdb_loader
├── pipelines/           # daily_ingest.py + demo.py (orquestrador do demo)
├── tracking/            # app.py + meta_capi.py + google_conv.py + event_log.py
└── dashboard/           # streamlit_app.py
dbt/models/              # staging → intermediate → marts (+ reconciliação)
docs/                    # arquitetura, setup, metodologia, demo
tests/                   # pytest (sem rede; DuckDB local)
```

## Produção (dados reais)

```bash
pip install -e ".[live,dbt]"
cp .env.example .env          # preencha credenciais; DATA_SOURCE=live, WAREHOUSE_BACKEND=bigquery
ads-ingest                    # coleta → BigQuery
cd dbt && dbt build           # modelagem + KPIs
uvicorn ads_framework.tracking.app:app --reload   # API de tracking
```

Para publicar o dashboard, veja **[docs/deploy.md](docs/deploy.md)**.

Veja **[docs/setup.md](docs/setup.md)** para obter as credenciais,
**[docs/architecture.md](docs/architecture.md)** para a arquitetura,
**[docs/measurement-methodology.md](docs/measurement-methodology.md)** para a
metodologia (KPIs, nomenclatura, atribuição) e **[docs/demo.md](docs/demo.md)**
para o modo demo.

## Status

| Fase | Entrega | Estado |
|---|---|---|
| 0 | Fundação (config, CI, deps) | ✅ |
| 1 | Ingestão Google + Meta (BigQuery/DuckDB) | ✅ |
| 2 | Modelagem dbt + KPIs unificados + reconciliação | ✅ |
| 3 | Tracking server-side (CAPI + GA4 / dry-run) | ✅ |
| 4 | Modo demo offline + dashboard Streamlit | ✅ |
| 5 | Dashboard Looker Studio + cron (dados reais) | 🔜 conectar à conta |
