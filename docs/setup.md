# Setup — obtendo credenciais e rodando

## 0. Instalação

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[live,dbt,dev]"   # produção (APIs reais + BigQuery)
# Para o modo demo offline, use:  pip install -e ".[demo,dev]"
cp .env.example .env   # preencha as credenciais (ver abaixo)
```

## 1. BigQuery (data warehouse)

1. Crie um projeto no Google Cloud e habilite a **BigQuery API**.
2. Crie uma **service account** com o papel *BigQuery Data Editor* + *BigQuery Job User*.
3. Gere uma chave JSON e aponte `GOOGLE_APPLICATION_CREDENTIALS` para ela
   (ou use `gcloud auth application-default login` em dev).
4. Defina `GCP_PROJECT_ID` e `BQ_DATASET` no `.env`. O dataset é criado
   automaticamente na primeira ingestão.

## 2. Google Ads API

1. Solicite um **developer token** no Google Ads (API Center) — começa em modo
   de teste; peça aprovação para acessar contas de produção.
2. Crie credenciais **OAuth (Desktop)** no Google Cloud → `client_id` + `client_secret`.
3. Gere um **refresh token** (ex.: script `generate_user_credentials.py` da lib
   oficial google-ads-python).
4. Preencha `GOOGLE_ADS_*` no `.env`. Se a conta estiver sob um **MCC**, defina
   `GOOGLE_ADS_LOGIN_CUSTOMER_ID` com o ID do MCC.

## 3. Meta Marketing API (coleta)

1. Crie um app no [developers.facebook.com](https://developers.facebook.com)
   (tipo *Business*) e adicione o produto **Marketing API**.
2. Crie um **System User** no Business Manager com acesso à conta de anúncios e
   gere um token de longa duração com escopos `ads_read` (e `ads_management`).
3. Preencha `META_ACCESS_TOKEN` e `META_AD_ACCOUNT_ID` (id numérico, com ou sem
   `act_`).

## 4. Meta Conversions API (tracking)

1. No **Events Manager** → seu Pixel → *Configurações* → **Conversions API** →
   gere o token de acesso.
2. Preencha `META_PIXEL_ID` e `META_CAPI_ACCESS_TOKEN`. Use `META_TEST_EVENT_CODE`
   (aba *Testar eventos*) durante a validação.

## 5. GA4 (tracking Google)

1. No GA4 → *Admin* → *Data Streams* → seu stream web → **Measurement Protocol
   API secrets** → crie um secret.
2. Preencha `GA4_MEASUREMENT_ID` (G-XXXX) e `GA4_API_SECRET`.
3. Vincule o GA4 ao Google Ads e marque o evento como conversão para que ele
   alimente as campanhas.

## 6. Rodando

```bash
# Ingestão (janela padrão: últimos 7 dias)
ads-ingest
python -m ads_framework.pipelines.daily_ingest --start 2026-06-01 --end 2026-06-07
python -m ads_framework.pipelines.daily_ingest --source meta

# Modelagem dbt
cp dbt/profiles.example.yml ~/.dbt/profiles.yml   # ajuste
cd dbt && dbt build

# API de tracking
uvicorn ads_framework.tracking.app:app --reload
# POST http://localhost:8000/events  (ver schema em tracking/schemas.py)

# Testes e lint
pytest -q
ruff check src tests
```
