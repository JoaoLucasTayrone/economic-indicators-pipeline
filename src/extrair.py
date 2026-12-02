"""Extract: busca os dados brutos nas APIs do Banco Central (PTAX e SGS).

Este módulo só faz I/O de rede. Ele devolve os registros como a API mandou
(listas de dicts), sem converter tipos: limpar é trabalho do transformar.py.
"""

import logging
import time
from datetime import date, timedelta

import requests

log = logging.getLogger(__name__)

URL_PTAX = (
    "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
    "CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
)
URL_SGS = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"

SERIE_SELIC_META = 432
SERIE_IPCA = 433

TIMEOUT_SEGUNDOS = 30
# 1 chamada + 3 novas tentativas, esperando 1s, 2s e 4s entre elas (backoff exponencial).
ESPERAS_RETRY = (1, 2, 4)


class SemDados(Exception):
    """O SGS responde 404 quando o período não tem dados. Isso não é falha."""


def janelas_anuais(inicio: date, fim: date) -> list[tuple[date, date]]:
    """Divide [inicio, fim] em janelas de até 1 ano, sem sobreposição.

    Ex.: 2020-01-01..2021-06-30 -> [(2020-01-01, 2020-12-31), (2021-01-01, 2021-06-30)]
    """
    if inicio > fim:
        return []
    janelas = []
    atual = inicio
    while atual <= fim:
        try:
            proximo = atual.replace(year=atual.year + 1)
        except ValueError:  # 29/02 não existe no ano seguinte
            proximo = date(atual.year + 1, 3, 1)
        fim_janela = min(proximo - timedelta(days=1), fim)
        janelas.append((atual, fim_janela))
        atual = fim_janela + timedelta(days=1)
    return janelas


def _deve_tentar_de_novo(status: int) -> bool:
    # 429 (muitas requisições) e 5xx são temporários; outros 4xx são erro nosso
    # e repetir não resolve.
    return status == 429 or status >= 500


def get_json(url: str, params: dict, sessao: requests.Session | None = None):
    """GET com timeout e retry com backoff exponencial. Devolve o JSON da resposta."""
    cliente = sessao or requests
    esperas = list(ESPERAS_RETRY)
    while True:
        try:
            resposta = cliente.get(url, params=params, timeout=TIMEOUT_SEGUNDOS)
            if resposta.status_code == 404 and "Value(s) not found" in resposta.text:
                raise SemDados()
            if not _deve_tentar_de_novo(resposta.status_code):
                resposta.raise_for_status()  # 4xx definitivo: falha na hora
                return resposta.json()
            erro = f"HTTP {resposta.status_code}"
        except (requests.ConnectionError, requests.Timeout) as exc:
            erro = type(exc).__name__

        if not esperas:
            raise RuntimeError(f"Falha após {len(ESPERAS_RETRY) + 1} tentativas: {erro} em {url}")
        espera = esperas.pop(0)
        log.warning("%s em %s; nova tentativa em %ss", erro, url, espera)
        time.sleep(espera)


def extrair_dolar(inicio: date, fim: date, sessao=None) -> list[dict]:
    """Cotações PTAX do dólar. Formato das datas: 'MM-DD-AAAA' com aspas simples (literal OData)."""
    registros = []
    for a, b in janelas_anuais(inicio, fim):
        params = {
            "@dataInicial": f"'{a:%m-%d-%Y}'",
            "@dataFinalCotacao": f"'{b:%m-%d-%Y}'",
            "$format": "json",
        }
        lote = get_json(URL_PTAX, params, sessao)["value"]  # PTAX devolve {"value": [...]}
        log.info("PTAX %s..%s: %d registros", a, b, len(lote))
        registros.extend(lote)
    return registros


def extrair_sgs(codigo: int, inicio: date, fim: date, sessao=None) -> list[dict]:
    """Série do SGS. Formato das datas: 'dd/mm/aaaa'. Devolve [{'data': ..., 'valor': ...}]."""
    registros = []
    for a, b in janelas_anuais(inicio, fim):
        params = {
            "formato": "json",
            "dataInicial": f"{a:%d/%m/%Y}",
            "dataFinal": f"{b:%d/%m/%Y}",
        }
        try:
            lote = get_json(URL_SGS.format(codigo=codigo), params, sessao)
        except SemDados:
            lote = []
        log.info("SGS %d %s..%s: %d registros", codigo, a, b, len(lote))
        registros.extend(lote)
    return registros
