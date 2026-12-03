{#
  O RAW do ERP guarda todas as versões de cada registro (append-only).
  Esta macro devolve só a versão mais recente de cada id: a de maior
  atualizado_em; em empate (linha recarregada na fronteira do >=), a da
  carga mais recente. Usada por todos os modelos stg_erp__*.
#}
{% macro versao_atual(tabela, chave) -%}
    select *
    from {{ source('erp', tabela) }}
    qualify row_number() over (
        partition by {{ chave }}
        order by atualizado_em desc, _carregado_em desc
    ) = 1
{%- endmacro %}
