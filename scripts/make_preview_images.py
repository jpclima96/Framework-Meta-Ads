"""Gera imagens estáticas (PNG) dos marts para o README.

Lê o DuckDB do modo demo e produz um painel-resumo, para o portfólio ter
visual mesmo sem rodar o Streamlit. Rode após `ads-demo`:

    python scripts/make_preview_images.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from ads_framework.config import Settings  # noqa: E402
from ads_framework.warehouse import loader  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "img"
COLORS = {"google": "#4285F4", "meta": "#7C3AED"}


def _settings() -> Settings:
    return Settings(_env_file=None, warehouse_backend="duckdb")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    s = _settings()
    facts = loader.read_table("fct_campaign_daily", settings=s)
    facts["event_date"] = facts["event_date"].astype("datetime64[ns]")
    recon = loader.query(
        "select * from fct_conversion_reconciliation", settings=s
    )
    recon["event_date"] = recon["event_date"].astype("datetime64[ns]")

    fig, axes = plt.subplots(2, 2, figsize=(14, 8))
    fig.suptitle("Framework de Mensuração — Google + Meta Ads (dados sintéticos)", fontsize=15)

    # 1) Investimento por dia/canal
    ax = axes[0][0]
    for ch, g in facts.groupby("channel"):
        daily = g.groupby("event_date")["spend"].sum()
        ax.plot(daily.index, daily.values, label=ch, color=COLORS.get(ch))
    ax.set_title("Investimento diário por canal")
    ax.legend()
    ax.tick_params(axis="x", rotation=30)

    # 2) ROAS por canal
    ax = axes[0][1]
    by_ch = facts.groupby("channel").apply(
        lambda d: d["conversion_value"].sum() / d["spend"].sum(), include_groups=False
    )
    ax.bar(by_ch.index, by_ch.values, color=[COLORS.get(c) for c in by_ch.index])
    ax.set_title("ROAS por canal")
    for i, v in enumerate(by_ch.values):
        ax.text(i, v, f"{v:.1f}x", ha="center", va="bottom")

    # 3) CPA por canal
    ax = axes[1][0]
    cpa = facts.groupby("channel").apply(
        lambda d: d["spend"].sum() / d["conversions"].sum(), include_groups=False
    )
    ax.bar(cpa.index, cpa.values, color=[COLORS.get(c) for c in cpa.index])
    ax.set_title("CPA por canal (R$)")
    for i, v in enumerate(cpa.values):
        ax.text(i, v, f"R$ {v:.0f}", ha="center", va="bottom")

    # 4) Reconciliação server-side vs plataforma
    ax = axes[1][1]
    r = recon[recon["server_conversions"] > 0].groupby("event_date").sum(numeric_only=True)
    ax.plot(r.index, r["platform_conversions"], label="plataforma", color="#888")
    ax.plot(r.index, r["server_conversions"], label="server-side", color="#1a7f37")
    ax.set_title("Reconciliação de conversões (últimos 30d)")
    ax.legend()
    ax.tick_params(axis="x", rotation=30)

    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out_file = OUT / "dashboard_preview.png"
    fig.savefig(out_file, dpi=110)
    print(f"Imagem salva em {out_file}")


if __name__ == "__main__":
    main()
