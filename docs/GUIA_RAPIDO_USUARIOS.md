# Guia Rápido de Uso — Medidados V12

Este guia resume o uso diário do **Medidados V12** para consulta e análise de medidores de vazão da COGERH.

---

## 1. Antes de começar

- Para consultar dados diretamente pela **API interna**, seu computador precisa estar na **rede da empresa** ou conectado à **VPN**.
- A pasta do executável (`Medidados.exe`) deve conter:
  - `Medidores - 2026.xlsx` (base de filtros e identificação dos medidores),
  - `.env` configurado com `MEDIDADOS_API_URL` e `MEDIDADOS_API_KEY` (fornecidos pela equipe/TI).
- Você **não precisa** ter o Oracle Instant Client instalado nem acesso direto à porta `1521`.

> **Modo offline (arquivos locais):** mesmo sem rede/VPN, é possível arrastar ou selecionar planilhas `.csv`, `.xls` ou `.xlsx` diretamente na tela inicial.

---

## 2. Como consultar um medidor pela API

1. Abra o `Medidados.exe`.
2. Selecione os filtros na tela inicial:
   - **Bacia Hidrográfica:** filtra a lista de medidores pela bacia desejada.
   - **Tipo de Medidor:** restringe os medidores por tipo (quando aplicável).
   - **Medidor:** escolha o medidor desejado na lista suspensa.
   - **Período:** informe **Data Inicial** e **Data Final** no formato `DD/MM/AAAA` (ex.: `01/01/2026` a `31/01/2026`).
3. Clique para carregar os dados e abrir o dashboard.
4. No dashboard, você pode:
   - inspecionar os gráficos de vazão, velocidade/volume, qualidade e status,
   - abrir a janela de **Anomalias** pela barra lateral para verificar saltos ou quedas no totalizado,
   - acessar a tela de **Instruções** dentro do próprio app para mais detalhes.

---

## 3. Problemas comuns e o que fazer

| Situação | Possível causa | O que fazer |
| :--- | :--- | :--- |
| **API indisponível / timeout** | Computador fora da rede/VPN, serviço da API parado ou URL incorreta. | Verifique sua conexão com a rede interna/VPN, confirme `MEDIDADOS_API_URL` no `.env` e, se persistir, acione a equipe responsável/TI. |
| **Erro de autenticação (401)** | `MEDIDADOS_API_KEY` ausente ou inválida no `.env`. | Solicite a chave atualizada à equipe responsável e atualize o arquivo `.env`. |
| **Medidor não encontrado (404)** | Tabela do medidor inexistente ou divergente na base `ELIPSECONSULTA`. | Confirme o nome/número de série na planilha `Medidores - 2026.xlsx` e comunique à equipe para checar a tabela no Oracle. |
| **Data inválida (400)** | Período fora do padrão esperado. | Digite as datas exatamente no formato `DD/MM/AAAA`. |
| **Sem dados no período** | Não há registros para o intervalo selecionado. | Amplie o intervalo de datas ou teste outro período. |
| **Preciso analisar agora e a API está fora** | Indisponibilidade temporária do servidor/rede. | Utilize o carregamento manual de arquivo `.csv`, `.xls` ou `.xlsx` na tela inicial. |

---

## 4. Suporte

Em caso de dúvidas, divergência nos filtros ou indisponibilidade prolongada da API, entre em contato com a **equipe GEMED** informando:
- nome ou número de série do medidor,
- período consultado (`DD/MM/AAAA`),
- mensagem de erro exibida (se houver).
