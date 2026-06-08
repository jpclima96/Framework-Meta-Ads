"""Entrypoint de deploy do dashboard.

O Streamlit Community Cloud (e os hosts em container) apontam para este arquivo
na raiz do repositório. Ele garante um caminho de DuckDB absoluto/estável e
delega para o app real em `ads_framework.dashboard.streamlit_app`.

    streamlit run streamlit_app.py
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Caminho gravável e estável para o arquivo DuckDB do modo demo.
os.environ.setdefault("DUCKDB_PATH", str(ROOT / "data" / "ads_framework.duckdb"))

# Importação após configurar o ambiente.
from ads_framework.dashboard.streamlit_app import main  # noqa: E402

main()
