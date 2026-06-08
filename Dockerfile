# Imagem do dashboard (modo demo). Serve para Render, Railway, Fly.io, Cloud Run.
FROM python:3.11-slim

# git é usado por algumas dependências do dbt durante a instalação.
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .

RUN pip install --no-cache-dir -e ".[demo]"

# Pré-gera os dados sintéticos + marts na build (cold start rápido).
# Usa o builder em processo (mesma SQL do dbt), sem invocar o executável dbt.
RUN python -c "from ads_framework.pipelines import demo; from ads_framework.warehouse import demo_marts; s=demo.demo_settings(); demo.seed_data(s); demo_marts.build_marts(s)"

EXPOSE 8501

# $PORT é injetado por alguns hosts (Cloud Run/Render); cai para 8501 localmente.
ENV PORT=8501
CMD ["sh", "-c", "streamlit run streamlit_app.py --server.port=${PORT} --server.address=0.0.0.0"]
