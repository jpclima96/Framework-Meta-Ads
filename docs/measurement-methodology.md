# Metodologia de Mensuração

Este documento é a fonte da verdade conceitual do framework: como nomeamos,
medimos e atribuímos resultados. O código (dbt + conectores) implementa o que
está aqui.

## 1. Convenção de nomenclatura de campanhas

Padronizar nomes é o que torna possível agrupar e comparar canais. Formato:

```
[canal]_[objetivo]_[publico]_[oferta]_[data]
ex.: meta_conv_lookalike_blackfriday_2026-11
     google_search_branded_institucional_2026-06
```

E **sempre** usar UTMs consistentes nos destinos:

| Parâmetro | Valor |
|---|---|
| `utm_source` | `google` \| `meta` |
| `utm_medium` | `cpc` \| `paid_social` |
| `utm_campaign` | mesmo nome da campanha na plataforma |
| `utm_content` | id/nome do anúncio |

> O dbt assume `channel` derivado da fonte (google/meta). UTMs são o elo com o
> tracking de conversões no site.

## 2. KPIs canônicos

Definidos uma única vez em `dbt/models/marts/fct_campaign_daily.sql`:

| KPI | Fórmula | Lê-se |
|---|---|---|
| **CPM** | spend / impressions × 1000 | custo por mil impressões |
| **CTR** | clicks / impressions | taxa de clique |
| **CPC** | spend / clicks | custo por clique |
| **CPA** | spend / conversions | custo por aquisição |
| **ROAS** | conversion_value / spend | retorno sobre investimento |

Regras:
- Toda divisão usa `safe_divide` (sem erro/zero quando o denominador é 0).
- `conversions` e `conversion_value` seguem a definição de conversão de cada
  plataforma (Meta: ver `CONVERSION_ACTION_TYPES` em `connectors/meta_ads.py`).

## 3. Modelo de atribuição

- **Base oficial dos relatórios:** *last-click* por canal (o que cada
  plataforma reporta nativamente). É o número que vai ao dashboard.
- **Camada de conferência:** as conversões enviadas server-side
  (`raw_server_events`) permitem reconciliar o que o site registrou contra o
  que as plataformas atribuíram — útil para detectar sub/super-contagem.
- **Evolução:** com volume suficiente, comparar com *data-driven attribution*
  (GA4) e estudos de incrementalidade (geo-lift / conversion lift) para medir
  o efeito real além do last-click.

## 4. Resiliência do tracking (server-side)

- Cada conversão tem um `event_id` único, enviado tanto pelo Pixel (browser)
  quanto pela CAPI (servidor) → **deduplicação** evita contagem dupla.
- PII (email, telefone, nome) é **hasheada em SHA-256** antes do envio (Meta
  exige; melhora matching sem expor dado pessoal).
- `fbc`/`fbp`/`gclid` melhoram o casamento da conversão com o clique de anúncio.

## 5. Reconciliação (sanidade dos números)

Checklist recorrente:
1. `fct_campaign_daily` somado por dia/canal bate com o painel nativo
   (tolerância pequena por fuso/atraso de conversão).
2. Reprocessar uma janela não muda a contagem de linhas (idempotência).
3. Eventos do `POST /events` aparecem no Events Manager (Meta) e no DebugView
   (GA4) com o mesmo `event_id`.
