{#
  Onde cada modelo é criado. O padrão do dbt concatena (BCB_STAGING); aqui:
  - sem schema próprio (marts): schema do target -> BCB (prod) ou BCB_CI (ci).
  - com schema próprio (staging): em prod usa o nome puro -> STAGING;
    fora de prod prefixa com o target -> BCB_CI_STAGING, isolado do prod.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- elif target.name == 'prod' -%}
        {{ custom_schema_name | trim }}
    {%- else -%}
        {{ target.schema }}_{{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
