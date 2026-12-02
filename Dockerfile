# Imagem do pipeline: extração (src.main) e carga (src.carregar).
# A mesma imagem roda local, no CI e no Airflow.

# Imagem oficial, enxuta e com versão fixa do Python.
FROM python:3.12-slim

# Sem .pyc, logs aparecem na hora, pip sem cache nem aviso de versão,
# pytest sem pasta de cache (o código é só leitura para o usuário do container).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTEST_ADDOPTS="-p no:cacheprovider"

WORKDIR /app

# Dependências antes do código: a camada do pip fica em cache e só é
# refeita quando o requirements.txt muda, não a cada alteração no código.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY src/ src/
COPY tests/ tests/

# Não roda como root: se o processo for comprometido, o estrago é menor.
RUN useradd --create-home pipeline && mkdir -p data && chown pipeline data
USER pipeline

# Sem comando padrão útil de propósito: quem roda escolhe a etapa.
CMD ["python", "-m", "src.main", "--help"]
