# Plano de Distribuição Interna — Medidados (Arquitetura com API)

Este documento descreve o plano para substituir a conexão direta ao Oracle no cliente desktop por uma **API REST interna (FastAPI)**, facilitando a distribuição do executável para os colaboradores sem expor credenciais, sem empacotar o Oracle Instant Client e sem exigir liberação da porta `1521` nas máquinas dos usuários.

---

## 1. Backend — Criação da API Interna (FastAPI)
- [x] Criar a estrutura do servidor em `api/` (`api/main.py`, `api/routers/medidores.py`, `api/schemas.py`, `api/security.py`).
- [x] Reaproveitar `src/services/database.py` no servidor para executar as consultas no Oracle (`ELIPSECONSULTA`) com `oracledb` + Instant Client.
- [x] Expor os endpoints equivalentes às funções atuais de `database.py`:
  - `GET /health` — verificação de status da API e conexão com o Oracle (`test_connection`, com cache curto).
  - `GET /health/live` — verificação leve de liveness, sem acesso ao Oracle.
  - `GET /medidores/tabelas` — lista de tabelas disponíveis (`list_medidor_tables`).
  - `GET /medidores/seriais` — mapa de seriais/medidores (`get_medidor_serial_map`).
  - `GET /medidores/{medidor}/dados` — consulta de dados por período (`fetch_medidor_data` com `data_inicio` e `data_fim`).
- [x] Configurar autenticação simples para uso interno (`X-API-Key` via header, com suporte opcional a evolução para usuário/AD).
- [x] Configurar CORS e tratamento padronizado de erros HTTP (`400`, `401`, `404`, `500`).

## 2. Cliente Desktop — Migração para Consumo da API
- [x] Criar `src/services/api_client.py` mantendo a mesma interface pública de `database.py` (`test_connection`, `list_medidor_tables`, `get_medidor_serial_map`, `fetch_medidor_data`), usando `httpx`.
- [x] Atualizar as chamadas na UI (`src/ui/app.py`) para usar `api_client.py` em vez de `database.py`.
- [x] Substituir as variáveis `ORACLE_*` no `.env.example` do cliente por `MEDIDADOS_API_URL` e `MEDIDADOS_API_KEY`.
- [x] Remover `oracledb` do `requirements.txt` do cliente (mantendo em `requirements-api.txt` separado para o servidor).

## 3. Segurança e Infraestrutura (Servidor)
- [x] Confirmado na solicitação de deploy que o usuário Oracle existente possui acesso **exclusivamente de leitura (`SELECT`)** no esquema `ELIPSECONSULTA`; não é necessário criar novo usuário.
- [ ] Hospedar a API em um servidor/VM interna da empresa (com `uvicorn` / Docker / serviço Windows) que já tenha acesso à porta `1521` do Oracle.
- [x] Garantir que o `.env` do servidor (com credenciais Oracle) nunca seja versionado no Git (`.env` está no `.gitignore`).
- [ ] Configurar HTTPS obrigatório fora de `localhost` (proxy reverso interno com `--proxy-headers` / `--forwarded-allow-ips`) e liberar acesso pela rede interna/VPN.
- [x] Endurecimento da API (Fase 1): rate limit em memória por IP (geral e `/health`), limites máximo/padrão de linhas e período de datas, cache no `/health` + `/health/live` sem Oracle, docs/OpenAPI desabilitados por padrão, erros 500 sem vazamento de detalhes, remoção do `MEDIDADOS_ALLOW_NO_AUTH`, validação de identificadores Oracle e timeouts de conexão/consulta.
- [x] Testes automatizados de segurança/limites da API em `tests/test_api_security.py`.
- [x] Endurecimento do cliente desktop: HTTPS obrigatório fora de `localhost`, bloqueio de redirecionamentos, codificação de `table_name` na URL e limpeza segura de arquivos temporários CSV.
- [x] Dependências fixadas com lockfiles e hashes SHA-256 (`requirements.lock`, `requirements-api.lock`, `requirements-dev.lock`), CI de testes/`pip-audit`/`bandit` e Dependabot configurado.
- [x] PRs do Dependabot revisados e mergeados; lockfiles sincronizados (`pandas` 3.1.2 em `requirements.lock`/`requirements-build.lock` e `fastapi` 0.168.3 em `requirements-api.lock`). Exceção temporária no CI para `CVE-2026-137940` (Pillow 13.0.0 sem versão corrigida).
- [x] Dependências de empacotamento isoladas em `requirements-build.txt`/`requirements-build.lock` (PyInstaller + dependências do cliente), sem misturar ao lock de desenvolvimento nem ao `.venv` do cliente.
- [x] Actions do GitHub fixadas por commit SHA e `.env.*` (exceto `.env.example` e `.env.cliente.example`) incluído no `.gitignore`.

## 4. Empacotamento e Distribuição do Executável (`.exe`)
- [x] Atualizar o `medidados.spec` (PyInstaller) removendo a necessidade de empacotar `instantclient_23_26` e `oracledb` (`excludes=['oracledb', 'fastapi', 'uvicorn', 'api', 'src.services.database']` e `hiddenimports` de `httpx`, `dotenv`, `tkinterdnd2` e `PIL._tkinter_finder`).
- [x] Carregar o `.env` do cliente por caminho explícito: ao lado do `Medidados.exe` quando congelado e na raiz do projeto em desenvolvimento.
- [x] Incluir apenas `Medidores - 2026.xlsx`, `logo.ico`, `src/core/column_mappings.json` e o `.env` do cliente (URL/chave da API) no pacote de distribuição; `scripts/preparar_pacote.py` valida os recursos e recusa chaves Oracle/valores de exemplo.
- [x] Gerar o executável com PyInstaller a partir de `medidados.spec` (via `instalador.bat`, lockfile com hashes e ambiente `.venv-build` isolado).
- [ ] Testar o `Medidados.exe` em uma máquina limpa verificando:
  - [ ] Carregamento dos filtros pela planilha `Medidores - 2026.xlsx`.
  - [ ] Comunicação com a API (listagem e carga de dados por período).
  - [ ] Carga manual de arquivos CSV/Excel (fluxo legado).
  - _Nota: smoke test local já realizado (exe abriu, respondeu e fechou; recursos e `.env` validados no pacote; sem credenciais Oracle, `oracledb`, `fastapi`, `uvicorn` ou `api`)._
- [x] Validação local do pacote e da integração: PyInstaller 6.18.0 com lockfile, recursos conferidos, `.env` do pacote somente com chaves do cliente, ausência de `oracledb`/`fastapi`/`uvicorn`/`api`, smoke test do `.exe` (abriu e respondeu) e teste do `api_client` contra API FastAPI local (health, tabelas, seriais, dados e autenticação).
- [x] Atualizar o `instalador.bat` local (arquivo ignorado pelo Git) para usar `.venv-build`, instalar `requirements-build.lock` com hashes, compilar para `dist/Medidados`, gravar o `.env` do cliente e validar o pacote.

## 5. Documentação para Usuários
- [x] Criar um guia rápido de uso (1 página) em `docs/GUIA_RAPIDO_USUARIOS.md` explicando:
  - Necessidade de estar na rede da empresa ou conectado na **VPN** para acessar a API.
  - Como filtrar por **Bacia Hidrográfica**, **Tipo de Medidor**, **Medidor** e **Período** (`DD/MM/AAAA`).
  - O que fazer caso a API esteja indisponível ou o medidor não seja encontrado.
- [x] Publicar a central de documentos no GitHub Pages (`docs/index.html`) como menu para a solicitação de deploy da TI, guia rápido e repositório.
- [x] Atualizar a solicitação de deploy com variáveis de ambiente, cabeçalhos de proxy reverso, fluxo de segurança e referências ao empacotamento do cliente.
