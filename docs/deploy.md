# Deploy do dashboard

O dashboard Streamlit roda no **modo demo** (dados sintéticos). Como o arquivo
DuckDB é gerado em runtime e não vai para o git, o app é **auto-suficiente**:
no primeiro acesso, se os marts não existirem, ele gera os dados e **constrói os
marts direto no DuckDB** (`ensure_demo_data()` em `dashboard/streamlit_app.py`,
executado uma vez por container).

> Em runtime o app **não invoca o executável `dbt`** (subprocesso é frágil em
> alguns hosts, ex.: versão de Python na nuvem). Ele usa um builder em processo
> (`warehouse/demo_marts.py`) com a **mesma SQL** dos modelos dbt — que seguem
> sendo a fonte canônica para `ads-demo` e o CI.

O entrypoint de deploy é o **`streamlit_app.py` na raiz** do repositório.

---

## Opção 1 — Streamlit Community Cloud (recomendado, grátis)

Melhor caminho para portfólio: conecta direto no GitHub, HTTPS e URL pública.

1. Faça o **merge do PR** (ou aponte para a branch) para que o `main` tenha o código.
2. Acesse <https://share.streamlit.io> e entre com o GitHub.
3. **New app** e preencha:
   - **Repository:** `jpclima96/Framework-Meta-Ads`
   - **Branch:** `main`
   - **Main file path:** `streamlit_app.py`
4. **Advanced settings** → Python **3.11**. As dependências são lidas do
   `requirements.txt` (`-e .[demo]`), que já instala tudo (DuckDB, dbt, Streamlit).
5. **Deploy**. No primeiro carregamento o app gera os dados (~10s) e exibe o
   dashboard. Cada novo deploy/cold start regenera os dados sintéticos.

> Não há segredos a configurar — o modo demo não usa credenciais.

---

## Opção 2 — Docker (Render, Railway, Fly.io, Cloud Run)

Há um `Dockerfile` que instala o app e **pré-gera os dados na build** (cold start
instantâneo). A imagem expõe a `$PORT` (ou 8501).

```bash
docker build -t ads-dashboard .
docker run -p 8501:8501 ads-dashboard
# abra http://localhost:8501
```

Hosts gerenciados:
- **Render / Railway:** crie um *Web Service* a partir do repo, runtime **Docker**.
  Eles injetam `$PORT` automaticamente (o `CMD` já usa `${PORT}`).
- **Google Cloud Run:**
  ```bash
  gcloud run deploy ads-dashboard --source . --region us-central1 --allow-unauthenticated
  ```
- **Fly.io:** `fly launch` (detecta o Dockerfile) e `fly deploy`.

---

## Opção 3 — Hugging Face Spaces

1. Crie um Space do tipo **Streamlit**.
2. Suba os arquivos do repo (ou conecte o GitHub).
3. Garanta um `requirements.txt` (já existe) e o `streamlit_app.py` na raiz.

---

## Rodando localmente (igual à produção)

```bash
pip install -e ".[demo]"
streamlit run streamlit_app.py
```

---

## Variante com dados reais (BigQuery)

O dashboard atual lê do DuckDB (demo). Para um dashboard sobre dados **reais** de
produção, o caminho usual **não é** o Streamlit lendo BigQuery, e sim o
**Looker Studio** conectado direto ao `fct_campaign_daily` (ver `docs/setup.md`).

Se ainda assim quiser o Streamlit sobre BigQuery:
1. Estenda `warehouse/loader.query()` para o backend `bigquery` (hoje só DuckDB).
2. Configure as credenciais como **secret** do host (ex.: em Streamlit Cloud,
   *App settings → Secrets* com o JSON da service account) e
   `WAREHOUSE_BACKEND=bigquery`.
3. Remova/condicione o `ensure_demo_data()` (não faz sentido em produção real).

---

## Checklist de troubleshooting

- **`ModuleNotFoundError: ads_framework`** → o host não instalou o pacote. Garanta
  o `requirements.txt` com `-e .[demo]` e Python 3.11.
- **App em branco / erro de tabela** → o seed falhou; veja os logs. Reproduza
  localmente com `streamlit run streamlit_app.py` (após `rm -f data/*.duckdb`).
- **Cold start lento** → use o Dockerfile (pré-gera os dados na build).
