with atual as ({{ versao_atual('emprestimos', 'emprestimo_id') }})

select emprestimo_id, banco, principal_brl, data_inicio, prazo_meses, spread_aa, indexador
from atual
