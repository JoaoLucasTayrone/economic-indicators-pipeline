-- Grão dos fatos mensais: um contrato/empréstimo por mês, sem repetição.
-- Um join errado no calendário duplicaria meses e inflaria receita e juros.
select 'fct_receita_contratos' as modelo, contrato_id as id, mes, count(*) as linhas
from {{ ref('fct_receita_contratos') }}
group by contrato_id, mes
having count(*) > 1

union all

select 'fct_juros_emprestimos', emprestimo_id, mes, count(*)
from {{ ref('fct_juros_emprestimos') }}
group by emprestimo_id, mes
having count(*) > 1
