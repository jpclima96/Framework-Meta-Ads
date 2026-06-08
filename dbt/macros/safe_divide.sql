{#
  Divisão segura, portável entre warehouses.
  - BigQuery: usa a função nativa safe_divide().
  - DuckDB / demais: usa x / nullif(y, 0) (retorna NULL quando o denominador é 0).
#}
{% macro safe_divide(numerator, denominator) %}
    {%- if target.type == 'bigquery' -%}
        safe_divide({{ numerator }}, {{ denominator }})
    {%- else -%}
        ({{ numerator }}) / nullif({{ denominator }}, 0)
    {%- endif -%}
{% endmacro %}
