with atual as ({{ versao_atual('contratos', 'contrato_id') }})

select contrato_id, cliente_id, data_inicio, data_fim, valor_mensal_base, indice_reajuste, status
from atual
