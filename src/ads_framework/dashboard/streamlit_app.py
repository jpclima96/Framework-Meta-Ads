"""Dashboard de mensuração (Streamlit) lendo os marts do DuckDB.

Roda offline, sobre os dados gerados pelo `ads-demo`:
    streamlit run src/ads_framework/dashboard/streamlit_app.py
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from ads_framework.config import Settings
from ads_framework.warehouse import loader


def _settings() -> Settings:
    # Modo demo: lê do DuckDB local.
    return Settings(_env_file=None, data_source="mock", warehouse_backend="duckdb")


@st.cache_resource(show_spinner="Preparando dados de demonstração (uma vez)...")
def ensure_demo_data() -> bool:
    """Garante que os marts existam. No deploy o DuckDB não vem no repo — então,
    se faltarem, geramos os dados sintéticos e construímos os marts direto no
    DuckDB (sem invocar o `dbt` por subprocesso, que é frágil em alguns hosts).
    Roda apenas uma vez por container (cache_resource)."""
    from ads_framework.pipelines import demo
    from ads_framework.warehouse import demo_marts

    s = demo.demo_settings()
    try:
        loader.query("select 1 from fct_campaign_daily limit 1", settings=s)
        return True
    except Exception:
        demo.seed_data(s)
        demo_marts.build_marts(s)
        return True


@st.cache_data(show_spinner=False)
def load_facts() -> pd.DataFrame:
    df = loader.read_table("fct_campaign_daily", settings=_settings())
    df["event_date"] = pd.to_datetime(df["event_date"])
    return df


@st.cache_data(show_spinner=False)
def load_reconciliation() -> pd.DataFrame:
    try:
        df = loader.query(
            "SELECT * FROM fct_conversion_reconciliation", settings=_settings()
        )
        df["event_date"] = pd.to_datetime(df["event_date"])
        return df
    except Exception:
        return pd.DataFrame()


def kpi_row(df: pd.DataFrame) -> None:
    spend = df["spend"].sum()
    conv = df["conversions"].sum()
    value = df["conversion_value"].sum()
    roas = value / spend if spend else 0
    cpa = spend / conv if conv else 0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Investimento", f"R$ {spend:,.0f}")
    c2.metric("Conversões", f"{conv:,.0f}")
    c3.metric("Receita", f"R$ {value:,.0f}")
    c4.metric("ROAS", f"{roas:,.2f}x")
    c5.metric("CPA", f"R$ {cpa:,.2f}")


def main() -> None:
    st.set_page_config(page_title="Ads Measurement Framework", layout="wide")
    st.title("📊 Framework de Mensuração — Google + Meta Ads")
    st.caption("Demo com dados sintéticos · pipeline EL → DuckDB → dbt → dashboard")

    ensure_demo_data()

    try:
        facts = load_facts()
    except Exception as exc:  # noqa: BLE001
        st.error(
            "Não foi possível ler os marts. Rode `ads-demo` primeiro para gerar "
            f"os dados.\n\nDetalhe: {exc}"
        )
        return

    # --- Filtros ---
    with st.sidebar:
        st.header("Filtros")
        channels = sorted(facts["channel"].unique())
        sel_channels = st.multiselect("Canal", channels, default=channels)
        min_d, max_d = facts["event_date"].min(), facts["event_date"].max()
        date_range = st.date_input("Período", value=(min_d, max_d))

    df = facts[facts["channel"].isin(sel_channels)]
    if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
        start, end = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
        df = df[(df["event_date"] >= start) & (df["event_date"] <= end)]

    kpi_row(df)
    st.divider()

    # --- Série temporal ---
    daily = (
        df.groupby(["event_date", "channel"], as_index=False)
        .agg(spend=("spend", "sum"), conversion_value=("conversion_value", "sum"))
    )
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Investimento por dia")
        fig = px.area(daily, x="event_date", y="spend", color="channel")
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        st.subheader("Investimento por canal")
        by_channel = df.groupby("channel", as_index=False)["spend"].sum()
        fig = px.bar(by_channel, x="channel", y="spend", color="channel")
        st.plotly_chart(fig, use_container_width=True)

    # --- Top campanhas ---
    st.subheader("Top campanhas por investimento")
    top = (
        df.groupby(["channel", "campaign_name"], as_index=False)
        .agg(
            spend=("spend", "sum"),
            conversions=("conversions", "sum"),
            conversion_value=("conversion_value", "sum"),
        )
    )
    top["ROAS"] = (top["conversion_value"] / top["spend"]).round(2)
    top["CPA"] = (top["spend"] / top["conversions"]).round(2)
    top = top.sort_values("spend", ascending=False).head(15)
    st.dataframe(top, use_container_width=True, hide_index=True)

    # --- Reconciliação server-side ---
    recon = load_reconciliation()
    if not recon.empty:
        st.subheader("Reconciliação: conversões server-side vs plataforma")
        recon = recon[recon["channel"].isin(sel_channels)]
        agg = (
            recon.groupby("event_date", as_index=False)
            .agg(
                platform=("platform_conversions", "sum"),
                server=("server_conversions", "sum"),
            )
        )
        melted = agg.melt(
            id_vars="event_date", value_vars=["platform", "server"],
            var_name="fonte", value_name="conversões",
        )
        fig = px.line(melted, x="event_date", y="conversões", color="fonte")
        st.plotly_chart(fig, use_container_width=True)


if __name__ == "__main__":
    main()
