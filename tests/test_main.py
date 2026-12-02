from src.main import ptax_para_tabela, salvar, sgs_para_tabela


def test_ptax_mantem_valores_como_texto_e_ordem_recebida():
    registros = [
        {"cotacaoCompra": 5.6874, "cotacaoVenda": 5.688, "dataHoraCotacao": "2025-04-23 13:06:30.443"},
        {"cotacaoCompra": 5.6874, "cotacaoVenda": 5.688, "dataHoraCotacao": "2025-04-23 13:06:30.416"},
    ]
    df = ptax_para_tabela(registros)

    assert list(df.columns) == ["COTACAO_COMPRA", "COTACAO_VENDA", "DATA_HORA_COTACAO"]
    assert df.loc[0].tolist() == ["5.6874", "5.688", "2025-04-23 13:06:30.443"]
    assert len(df) == 2  # duplicadas NÃO são removidas: isso é trabalho do dbt


def test_ptax_campo_ausente_vira_nulo():
    df = ptax_para_tabela([{"cotacaoVenda": 5.1, "dataHoraCotacao": "2025-01-02 13:00:00"}])
    assert df.loc[0, "COTACAO_COMPRA"] is None


def test_sgs_inclui_codigo_da_serie_e_nao_converte_nada():
    df = sgs_para_tabela(432, [{"data": "01/01/2020", "valor": "4.50"}])
    assert df.loc[0].tolist() == ["432", "01/01/2020", "4.50"]


def test_ptax_vazio_tem_colunas():
    df = ptax_para_tabela([])
    assert df.empty and list(df.columns) == ["COTACAO_COMPRA", "COTACAO_VENDA", "DATA_HORA_COTACAO"]


def test_salvar_e_deterministico(tmp_path):
    df = sgs_para_tabela(433, [{"data": "01/01/2020", "valor": "0.21"}])
    caminho = tmp_path / "sgs.csv"
    salvar(df, caminho)
    primeiro = caminho.read_bytes()
    salvar(df, caminho)

    assert primeiro == b"CODIGO_SERIE,DATA,VALOR\n433,01/01/2020,0.21\n"
    assert caminho.read_bytes() == primeiro
