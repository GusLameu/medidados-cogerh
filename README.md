# Medidados V12 - Análise de Medidores de Vazão

Aplicativo desktop em Python para análise técnica de medidores de vazão da COGERH, com consulta via **API interna (FastAPI)** ao banco Oracle (`ELIPSECONSULTA`), leitura de arquivos CSV/Excel, detecção de anomalias no totalizado, cálculo de métricas de vazão e qualidade e visualização em dashboards interativos (gráficos de linha e roscas).

## Funcionalidades

- Consulta de dados via **API REST interna (FastAPI)** conectada ao banco **Oracle** (`ELIPSECONSULTA`), com filtros por **Bacia Hidrográfica**, **Tipo de Medidor**, **Medidor** e **Período** (`Data Inicial` / `Data Final`).
- Leitura de arquivos locais de medidores (CSV, XLS, XLSX) via drag and drop ou seleção de arquivo.
- Identificação automática do tipo, modelo e bacia do medidor a partir do número de série.
- Cálculo de métricas de vazão (faixas, média, acumulado).
- Detecção automática de anomalias no totalizado com janela dedicada de inspeção.
- Análise de qualidade de sinal e status hidráulico.
- Tela de instruções integrada ao aplicativo.
- Dashboard interativo com:
  - gráfico principal de vazão / velocidade / volume (conforme modelo),
  - gráficos de rosca para qualidade e status,
  - tela detalhada por modelo (ex.: NF750).
- Suporte a layout simplificado para o modelo MV145, com foco em vazão e volume.

## Novidades da versão 12.0

- **Arquitetura com API interna (FastAPI):** criação do backend em `api/` para centralizar o acesso ao Oracle (`ELIPSECONSULTA`) com autenticação via header `X-API-Key`, CORS configurável e endpoints padronizados (`/health`, `/health/live`, `/medidores/tabelas`, `/medidores/seriais`, `/medidores/{medidor}/dados`).
- **Endurecimento de segurança da API:** rate limit em memória por IP, limites máximos de linhas e de período nas consultas, cache curto no `/health`, `/health/live` sem acesso ao Oracle, documentação interativa (`/docs`, `/redoc`, `/openapi.json`) desabilitada por padrão, erros internos sem detalhes técnicos (apenas código de referência), remoção do bypass de autenticação (`MEDIDADOS_ALLOW_NO_AUTH`), validação de identificadores Oracle e timeouts de conexão/consulta.
- **Cliente desktop desacoplado do Oracle:** criação de `src/services/api_client.py` (usando `httpx`) mantendo a mesma interface pública de `src/services/database.py`, permitindo distribuir o cliente sem `oracledb` nem credenciais do banco.
- **Dependências separadas:** `requirements.txt` enxuto para o cliente desktop e `requirements-api.txt` dedicado ao servidor da API.
- **Configuração por ambiente:** `.env.example` atualizado com `MEDIDADOS_API_URL` e `MEDIDADOS_API_KEY` para o cliente e variáveis `ORACLE_*` comentadas para o servidor.
- **Funcionalidades acumuladas recentes (v11+):** tela de instruções integrada, detecção de anomalias no totalizado com janela dedicada, confirmação de exportação e refatoração modular da UI.
- **Dependências atualizadas:** `pandas` 3.1.2 no cliente e `fastapi` 0.168.3 na API, com lockfiles sincronizados e PRs do Dependabot integrados à `main`.
- **Documentação e distribuição:** central de documentos em `docs/index.html` (GitHub Pages), solicitação de hospedagem da API para a TI em `docs/SOLICITACAO_DEPLOY_API_TI.html` e guia rápido de usuários em `docs/GUIA_RAPIDO_USUARIOS.md`.

## Estrutura do projeto

```text
medidados-cogerh/
├── main.py                # Ponto de entrada da aplicação desktop
├── medidados.spec         # Configuração do PyInstaller para gerar o .exe
├── Medidores - 2026.xlsx  # Base de lookup de medidores (ignorado pelo Git; obrigatório no pacote)
├── logo.ico               # Ícone da aplicação (ignorado pelo Git; obrigatório no pacote)
├── instalador.bat         # Script local de build (ignorado pelo Git)
├── .env.example           # Modelo de variáveis de ambiente (cliente e servidor)
├── .env.cliente.example   # Modelo do .env do cliente incluído no pacote (.env.cliente)
├── requirements.txt       # Dependências do cliente desktop
├── requirements.lock      # Lockfile do cliente desktop com hashes SHA-256
├── requirements-api.txt   # Dependências do servidor FastAPI
├── requirements-api.lock  # Lockfile do servidor FastAPI com hashes SHA-256
├── requirements-build.txt # Dependências do cliente + PyInstaller para gerar o .exe
├── requirements-build.lock # Lockfile de empacotamento com hashes SHA-256
├── requirements-dev.txt   # Ferramentas de desenvolvimento (pip-audit, bandit)
├── requirements-dev.lock  # Lockfile de desenvolvimento com hashes SHA-256
├── packages.txt           # Resumo da estrutura de pastas e arquivos do projeto
├── tasks.md               # Plano de distribuição interna (arquitetura com API)
├── .github/
│   ├── dependabot.yml     # Atualizações semanais de dependências pip e GitHub Actions
│   └── workflows/
│       ├── ci.yml         # Testes, pip-audit, bandit e compilação sintática
│       └── pages.yml      # Publicação da central de documentos no GitHub Pages
├── docs/
│   ├── .nojekyll          # Impede o processamento Jekyll no GitHub Pages
│   ├── index.html         # Central de documentos (GitHub Pages)
│   ├── SOLICITACAO_DEPLOY_API_TI.html # Solicitação de hospedagem da API para a TI
│   └── GUIA_RAPIDO_USUARIOS.md # Guia rápido para usuários finais
├── tests/
│   ├── test_anomaly_detection.py # Testes de detecção de anomalias
│   ├── test_api_client.py        # Testes do cliente HTTP (HTTPS, .env, erros)
│   ├── test_api_security.py      # Testes de segurança e limites da API
│   ├── test_dependency_locks.py  # Consistência entre requirements*.txt e .lock
│   └── test_packaging.py         # Validação do .env e dos recursos do pacote
├── scripts/
│   └── preparar_pacote.py # Valida o build e grava o .env do cliente junto ao .exe
├── api/
│   ├── main.py            # Aplicação FastAPI (/health, /health/live e rotas de medidores)
│   ├── config.py          # Configurações de limites, rate limit e documentação
│   ├── rate_limit.py      # Rate limit em memória por IP
│   ├── schemas.py         # Schemas Pydantic de resposta
│   ├── security.py        # Validação do header X-API-Key
│   └── routers/
│       └── medidores.py   # Endpoints /medidores/*
└── src/
    ├── core/
    │   ├── column_mappings.json       # Mapeamento de colunas por modelo
    │   └── config.py                  # Configurações globais (MAPA_COLUNAS, cores, modelos)
    ├── services/
    │   ├── anomaly_detection.py       # Detecção de anomalias no totalizado
    │   ├── api_client.py              # Cliente HTTP para a API interna (httpx)
    │   ├── database.py                # Integração com banco Oracle (usada no servidor da API)
    │   ├── data_processing.py         # Carregamento, limpeza e cálculo de métricas
    │   └── medidor_lookup.py          # Lookup de tipo/modelo/bacia via número de série
    ├── ui/
    │   ├── app.py                     # Janela inicial (consulta API / drag and drop)
    │   ├── anomalies_window.py        # Janela de análise de anomalias
    │   ├── dashboard_window.py        # Dashboard principal (layouts completo / simplificado)
    │   ├── detailed_dashboard_window.py # Tela de detalhamento por modelo
    │   ├── instructions_window.py     # Tela de instruções de uso
    │   ├── components/
    │   │   └── confirmation_dialog.py # Diálogo de confirmação
    │   └── dashboard/
    │       ├── chart_builder.py       # Construção de gráficos principais
    │       ├── hover_controller.py    # Controle de hover e tooltips
    │       ├── pie_chart_builder.py   # Construção dos gráficos de rosca
    │       ├── sidebar.py             # Barra lateral do dashboard
    │       └── types.py               # Tipos compartilhados do dashboard
    └── utils/
        ├── helpers.py                 # Funções utilitárias (resource_path para PyInstaller)
        └── logger.py                  # Configuração de logging da aplicação
```

## Arquivos de dependências (`.txt` e `.lock`)

- **`requirements*.txt`** declaram as dependências diretas e suas versões fixas; são a fonte mantida manualmente.
- **`requirements*.lock`** listam todas as dependências (diretas e transitivas) com versão fixa e hashes SHA-256, garantindo instalações reproduzíveis e íntegras.
- CI, build do executável e deploy usam os lockfiles com `--require-hashes`:

```bash
python -m pip install --require-hashes -r requirements.lock
```

- Ao atualizar uma versão em `requirements*.txt`, o `.lock` correspondente também deve ser regenerado. O teste `tests/test_dependency_locks.py` falha se as versões diretas divergirem entre `.txt` e `.lock`.

## Como executar em desenvolvimento

### Cliente desktop

1. Clonar o repositório:

```bash
git clone https://github.com/GusLameu/medidados-cogerh.git
cd medidados-cogerh
```

2. Criar e ativar um ambiente virtual (opcional, mas recomendado):

```bash
py -m venv .venv
.venv\Scripts\activate
```

3. Instalar as dependências do cliente (recomendado usar o lockfile com hashes):

```bash
python -m pip install --require-hashes -r requirements.lock
```

> `requirements.txt` declara as versões diretas; `requirements.lock` fixa também as dependências transitivas com hashes SHA-256.

4. Garantir que o arquivo `Medidores - 2026.xlsx` esteja na raiz do projeto (mesmo nível de `main.py`).

5. Criar o arquivo `.env` a partir de `.env.example` e configurar a URL/chave da API interna:

```env
MEDIDADOS_API_URL=http://localhost:8000
MEDIDADOS_API_KEY=sua-chave-interna
```

> Fora de `localhost`, o cliente exige `https://` em `MEDIDADOS_API_URL` (a chave `X-API-Key` não trafega em texto claro). Em desenvolvimento local, `http://localhost:8000` é aceito.

6. Executar a aplicação:

```bash
python main.py
```

### Servidor da API interna (FastAPI)

No servidor (ou máquina de desenvolvimento) com acesso ao banco Oracle:

1. Instalar as dependências da API (recomendado usar o lockfile com hashes):

```bash
python -m pip install --require-hashes -r requirements-api.lock
```

2. Configurar no `.env` do servidor as variáveis `ORACLE_*` (e `MEDIDADOS_API_KEY` se usar autenticação):

```env
MEDIDADOS_API_KEY=sua-chave-interna
ORACLE_HOST=seu_host
ORACLE_PORT=1521
ORACLE_SERVICE_NAME=seu_service_name
ORACLE_USER=seu_usuario
ORACLE_PASSWORD=sua_senha
ORACLE_SCHEMA=ELIPSECONSULTA
# Necessário para servidores Oracle 11g ou anterior (modo Thick):
ORACLE_CLIENT_LIB_DIR=C:\oracle\instantclient-basic-23.26.4.0.0\instantclient_23_26
```

3. Subir a API com `uvicorn`:

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000
```

> Em produção, publique atrás de um proxy reverso HTTPS. Ao usar proxy reverso, configure `--proxy-headers` e `--forwarded-allow-ips` com o IP confiável do proxy para que o rate limit por IP use o IP real do cliente.

## Segurança e qualidade

- **Dependências reprodutíveis:** versões diretas fixadas em `requirements*.txt` e lockfiles com hashes SHA-256 (`requirements.lock`, `requirements-api.lock`); ferramentas de desenvolvimento em `requirements-dev.lock` e de empacotamento em `requirements-build.lock`. O teste `tests/test_dependency_locks.py` garante a sincronização entre `.txt` e `.lock`.
- **CI (`/.github/workflows/ci.yml`):** executa os testes unitários (`tests/`), `pip-audit` (com exceção temporária para `CVE-2026-137940`, do Pillow 13.0.0, enquanto não houver versão corrigida), `bandit` e compilação sintática em cada push/PR; actions fixadas por commit SHA.
- **Dependabot:** atualizações semanais para pip e GitHub Actions, com PRs revisados e integrados à `main`.
- **Cliente desktop:** exige HTTPS fora de `localhost`, não segue redirecionamentos, codifica nomes de tabela na URL e remove arquivos temporários CSV com nome único ao finalizar/cancelar.
- **Segredos:** `.env` e variantes (`.env.*`, exceto `.env.example` e `.env.cliente.example`) são ignorados pelo Git; a chave da API nunca é registrada em log. O `.env` do cliente distribuído contém somente `MEDIDADOS_API_URL`, `MEDIDADOS_API_KEY` e, opcionalmente, `MEDIDADOS_API_TIMEOUT`.

Para rodar localmente as verificações de segurança:

```bash
python -m pip install --require-hashes -r requirements-dev.lock
python -m unittest discover -s tests -v
python -m pip_audit --progress-spinner off --ignore-vuln CVE-2026-137940
python -m bandit -r api src scripts main.py -ll -q
```

## Como gerar o executável (.exe)

O projeto inclui o `medidados.spec` e o script `instalador.bat` (local, ignorado pelo Git) para gerar o pacote em `dist/Medidados/`.

1. Criar o arquivo `.env.cliente` na raiz (ignorado pelo Git), contendo **somente** a configuração do cliente:

```env
MEDIDADOS_API_URL=https://api.interna.exemplo
MEDIDADOS_API_KEY=troque-por-uma-chave-interna
# MEDIDADOS_API_TIMEOUT=30
```

> Não coloque credenciais Oracle nesse arquivo. O `instalador.bat` valida as chaves e grava o `.env` final ao lado do `Medidados.exe`; o executável lê esse arquivo externo. O instalador usa um ambiente virtual isolado (`.venv-build`) para não misturar o PyInstaller às dependências do cliente.

2. Executar `instalador.bat` ou rodar manualmente:

```powershell
py -3 -m venv .venv-build
.venv-build\Scripts\python.exe -m pip install --require-hashes -r requirements-build.lock
.venv-build\Scripts\python.exe -m PyInstaller --noconfirm --clean medidados.spec --distpath dist
.venv-build\Scripts\python.exe scripts\preparar_pacote.py --dist dist\Medidados --env .env.cliente
```

3. O pacote será gerado em `dist/Medidados/`, contendo o `Medidados.exe`, os recursos embutidos (`logo.ico`, `Medidores - 2026.xlsx`, `column_mappings.json`, dependências) e o `.env` do cliente ao lado do executável. Distribua a pasta completa.

> O `medidados.spec` exclui `oracledb`, `fastapi`, `uvicorn`, `api` e `src.services.database`; credenciais Oracle e Instant Client não fazem parte do pacote. O projeto usa `resource_path()` para encontrar `logo.ico`, `Medidores - 2026.xlsx` e `column_mappings.json` tanto em desenvolvimento quanto no `.exe`. O `scripts/preparar_pacote.py` valida que os recursos existem no pacote e que o `.env` do cliente usa apenas `MEDIDADOS_API_URL`, `MEDIDADOS_API_KEY` e, opcionalmente, `MEDIDADOS_API_TIMEOUT`, recusando chaves Oracle e valores de exemplo.

> **Validação local já realizada:** build com PyInstaller 6.18.0 (via `requirements-build.lock`), recursos e `.env` do pacote conferidos, ausência de dependências do servidor no executável, smoke test do `Medidados.exe` (abriu e respondeu) e integração do `api_client` com API FastAPI local. O pacote final para distribuição deve ser gerado novamente com a URL HTTPS e a `MEDIDADOS_API_KEY` reais fornecidas pela TI.

## Documentação

- **Central de documentos (GitHub Pages):** [`docs/index.html`](docs/index.html) — https://guslameu.github.io/medidados-cogerh/
- **Solicitação de hospedagem da API para a TI:** [`docs/SOLICITACAO_DEPLOY_API_TI.html`](docs/SOLICITACAO_DEPLOY_API_TI.html)
- **Guia rápido de usuários:** [`docs/GUIA_RAPIDO_USUARIOS.md`](docs/GUIA_RAPIDO_USUARIOS.md)
- **Plano de distribuição interna e pendências:** [`tasks.md`](tasks.md)
- **Estrutura resumida de pastas e arquivos:** [`packages.txt`](packages.txt)

## Requisitos

- Python 3.11 ou superior.
- Windows (testado em ambiente corporativo GEMED).
- Acesso à rede interna / VPN para consumir a API do Medidados (no modo consulta ao banco).

## Status do projeto

- **Versão atual:** v12.0
- **Validação local concluída:** testes automatizados, lockfiles sincronizados, `pip-audit`, `bandit`, build do executável com PyInstaller, integração local cliente ↔ API e smoke test do `.exe`.
- **Foco atual:** implantação da API interna em servidor dedicado (pendente de hospedagem e HTTPS pela TI), geração do pacote final com URL/chave reais, teste do `.exe` em máquina limpa e distribuição (acompanhamento em `tasks.md`).

## Ideias futuras

- Novos dashboards específicos por modelo (além dos já existentes).
- Tela de configuração para faixas de qualidade / status hidráulico.
- Exportação avançada de relatórios (PDF com gráficos e indicadores consolidados).
- Evolução da autenticação da API interna (integração com usuário/AD).
