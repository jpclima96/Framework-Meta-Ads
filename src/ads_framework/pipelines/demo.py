"""Orquestrador do MODO DEMO — roda o framework inteiro offline.

Gera dados sintéticos, carrega no DuckDB, simula o tracking server-side e roda
o `dbt build` para popular staging/marts com KPIs reais. Tudo sem credenciais.

Uso:
    ads-demo                      # histórico padrão (MOCK_MONTHS meses)
    ads-demo --skip-dbt           # só carrega os dados crus
    python -m ads_framework.pipelines.demo
"""

from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
from pathlib import Path

from ads_framework.config import Settings
from ads_framework.mock import events as mock_events
from ads_framework.mock import generator as mock_generator
from ads_framework.pipelines import daily_ingest
from ads_framework.tracking import event_log
from ads_framework.warehouse import loader

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[3]
DBT_DIR = REPO_ROOT / "dbt"


def demo_settings(**overrides) -> Settings:
    """Settings fixos do modo demo (mock + duckdb + dry-run), sem ler .env."""
    base = dict(
        data_source="mock",
        warehouse_backend="duckdb",
        tracking_dry_run=True,
    )
    base.update(overrides)
    return Settings(_env_file=None, **base)


def _recent_conversions_by_channel(settings: Settings, days: int = 30) -> dict[str, float]:
    """Soma das conversões dos últimos `days` por canal, lidas das tabelas raw."""
    out: dict[str, float] = {}
    for channel, table in (("google", "raw_google_ads"), ("meta", "raw_meta_ads")):
        sql = (
            f"select coalesce(sum(conversions), 0) as c from \"{table}\" "
            f"where date::date >= (select max(date) from \"{table}\")::date - {days}"
        )
        out[channel] = float(loader.query(sql, settings=settings)["c"].iloc[0])
    return out


def seed_data(settings: Settings) -> dict[str, int]:
    """Gera e carrega insights sintéticos + eventos server-side no DuckDB."""
    start, end = mock_generator.default_history_window(settings)
    logger.info("Gerando dados sintéticos de %s a %s", start, end)

    results = daily_ingest.run(start=start, end=end, source="all", settings=settings)

    # Eventos server-side dimensionados como ~78% das conversões reais (30d),
    # para a reconciliação evidenciar uma diferença realista.
    recent = _recent_conversions_by_channel(settings, days=30)
    targets = mock_events.capture_targets(recent, settings=settings)
    events = mock_events.generate_events(days=30, counts_by_channel=targets, settings=settings)
    results["server_events"] = event_log.log_events(
        events, status="dry_run", settings=settings, replace_window=True
    )
    logger.info("Seed concluído: %s", results)
    return results


def run_dbt(settings: Settings) -> None:
    """Roda `dbt build` no target demo (DuckDB), apontando para o mesmo arquivo."""
    duckdb_abs = str((REPO_ROOT / settings.duckdb_path).resolve())
    env = {
        **os.environ,
        "DBT_PROFILES_DIR": str(DBT_DIR),
        "DBT_TARGET": "demo",
        "DUCKDB_PATH": duckdb_abs,
    }
    logger.info("Rodando dbt build (target=demo, duckdb=%s)", duckdb_abs)
    subprocess.run(
        ["dbt", "build", "--profiles-dir", str(DBT_DIR), "--target", "demo"],
        cwd=str(DBT_DIR),
        env=env,
        check=True,
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Modo demo (dados sintéticos + DuckDB)")
    parser.add_argument("--skip-dbt", action="store_true", help="não rodar o dbt build")
    args = parser.parse_args(argv)

    logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    settings = demo_settings()
    seed_data(settings)

    if args.skip_dbt:
        logger.info("Pulando dbt build (--skip-dbt).")
    else:
        run_dbt(settings)

    duckdb_abs = (REPO_ROOT / settings.duckdb_path).resolve()
    print(
        "\n✅ Demo pronto!\n"
        f"   DuckDB: {duckdb_abs}\n"
        "   Dashboard: streamlit run src/ads_framework/dashboard/streamlit_app.py\n",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
