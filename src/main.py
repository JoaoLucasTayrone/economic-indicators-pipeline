"""Extract: busca as séries no Banco Central e grava os dados BRUTOS em data/raw/.

ELT: aqui não há limpeza nem conversão de tipos. Tudo é gravado como texto,
exatamente como a API mandou; a transformação acontece depois, no dbt.

Uso: python -m src.main --desde 2020-01-01
"""

import argparse
import logging
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from src import extrair

log = logging.getLogger("extracao")

PASTA_SAIDA = Path("data/raw")

# Campo da API -> coluna da tabela RAW (mesmo nome, só em maiúsculas/snake_case).
COLUNAS_PTAX = {
    "cotacaoCompra": "COTACAO_COMPRA",
    "cotacaoVenda": "COTACAO_VENDA",
    "dataHoraCotacao": "DATA_HORA_COTACAO",
}


def _texto(valor):
    # None continua None (vira NULL no banco); o resto vira string sem alteração.
    return None if valor is None else str(valor)


def ptax_para_tabela(registros: list[dict]) -> pd.DataFrame:
    """Registros da PTAX -> DataFrame só de texto, na ordem recebida."""
    linhas = [{coluna: _texto(r.get(campo)) for campo, coluna in COLUNAS_PTAX.items()} for r in registros]
    return pd.DataFrame(linhas, columns=list(COLUNAS_PTAX.values()), dtype="object")


def sgs_para_tabela(codigo: int, registros: list[dict]) -> pd.DataFrame:
    """Registros do SGS -> DataFrame com o código da série (as duas séries vão para a mesma tabela)."""
    linhas = [{"CODIGO_SERIE": str(codigo), "DATA": _texto(r.get("data")), "VALOR": _texto(r.get("valor"))} for r in registros]
    return pd.DataFrame(linhas, columns=["CODIGO_SERIE", "DATA", "VALOR"], dtype="object")


def salvar(df: pd.DataFrame, caminho: Path) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    # \n em qualquer SO: mesma resposta da API -> mesmo arquivo, byte a byte.
    df.to_csv(caminho, index=False, lineterminator="\n", encoding="utf-8")


def _args() -> argparse.Namespace:
    ontem = date.today() - timedelta(days=1)
    p = argparse.ArgumentParser(description="Extrai dólar, Selic e IPCA do Banco Central (dados brutos).")
    p.add_argument("--desde", type=date.fromisoformat, required=True, help="data inicial AAAA-MM-DD")
    # Padrão é ontem: o dia de hoje ainda pode não ter cotação publicada.
    p.add_argument("--ate", type=date.fromisoformat, default=ontem, help="data final (padrão: ontem)")
    p.add_argument("--saida", type=Path, default=PASTA_SAIDA, help="pasta dos CSVs brutos")
    return p.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
    args = _args()
    if args.desde > args.ate:
        raise SystemExit(f"--desde ({args.desde}) é depois de --ate ({args.ate})")
    log.info("Período: %s a %s", args.desde, args.ate)

    ptax = ptax_para_tabela(extrair.extrair_dolar(args.desde, args.ate))
    sgs = pd.concat(
        [
            sgs_para_tabela(codigo, extrair.extrair_sgs(codigo, args.desde, args.ate))
            for codigo in (extrair.SERIE_SELIC_META, extrair.SERIE_IPCA)
        ],
        ignore_index=True,
    )
    salvar(ptax, args.saida / "ptax_cotacoes.csv")
    salvar(sgs, args.saida / "sgs_series.csv")

    log.info("===== Resumo =====")
    log.info("ptax_cotacoes.csv %5d linhas", len(ptax))
    for codigo, qtd in sgs["CODIGO_SERIE"].value_counts().sort_index().items():
        log.info("sgs_series.csv    %5d linhas (série %s)", qtd, codigo)


if __name__ == "__main__":
    main()
