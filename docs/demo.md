# Modo Demo (sem credenciais)

O projeto roda **100% offline**, com dados sintéticos, para fins de portfólio —
sem precisar de GA4, Meta ou Google Ads instalados em lugar nenhum. O mesmo
código que rodaria em produção (conectores → warehouse → dbt → tracking) é
exercitado; só trocamos a **fonte** e o **destino**.

## Como funciona (design dual)

Dois interruptores em `config.py` (via `.env` ou variáveis de ambiente):

| Variável | Produção | Demo |
|---|---|---|
| `DATA_SOURCE` | `live` (APIs reais) | `mock` (gerador sintético) |
| `WAREHOUSE_BACKEND` | `bigquery` | `duckdb` (arquivo local) |
| `TRACKING_DRY_RUN` | `false` (envia p/ Meta/GA4) | `true` (loga localmente) |

- **Dados sintéticos** (`src/ads_framework/mock/generator.py`): gera métricas
  diárias por anúncio **no mesmo schema** dos conectores reais, com
  sazonalidade semanal, tendência de crescimento e ruído — KPIs realistas
  (CTR, CPC, CPA, ROAS). Determinístico por `MOCK_SEED`.
- **DuckDB** (`warehouse/duckdb_loader.py`): warehouse local num arquivo
  `.duckdb`. O **mesmo SQL do dbt** roda nele via `dbt-duckdb`, então os marts
  e KPIs são realmente calculados — nada hardcoded.
- **Tracking dry-run** (`tracking/app.py`): o endpoint valida o evento e grava
  em `raw_server_events` sem chamar Meta/GA4. Os eventos sintéticos
  (`mock/events.py`) são dimensionados como ~78% das conversões reais, para a
  **reconciliação** (`fct_conversion_reconciliation`) mostrar uma diferença
  plausível entre server-side e plataforma.

## Rodando

```bash
pip install -e ".[dev,demo]"

# 1) Gera dados + carrega no DuckDB + roda dbt build (cria os marts/KPIs)
ads-demo

# 2) Dashboard interativo
streamlit run src/ads_framework/dashboard/streamlit_app.py

# (opcional) Regenera a imagem de preview do README
python scripts/make_preview_images.py
```

Saída de `ads-demo`: `data/ads_framework.duckdb` com as tabelas
`raw_google_ads`, `raw_meta_ads`, `raw_server_events`, os modelos
`stg_*`/`int_unified_spend` e os marts `fct_campaign_daily`, `dim_campaign`,
`fct_conversion_reconciliation`.

## Inspecionando direto no DuckDB

```bash
python -c "import duckdb; con=duckdb.connect('data/ads_framework.duckdb'); \
print(con.sql('select channel, round(sum(spend)) spend, round(sum(conversion_value)/sum(spend),2) roas from fct_campaign_daily group by 1'))"
```

## Migrando para dados reais

Sem trocar código: preencha as credenciais no `.env` (ver `docs/setup.md`) e
defina `DATA_SOURCE=live`, `WAREHOUSE_BACKEND=bigquery`, `TRACKING_DRY_RUN=false`.
O `dbt` usa o target `prod` (BigQuery) do `dbt/profiles.yml`.
