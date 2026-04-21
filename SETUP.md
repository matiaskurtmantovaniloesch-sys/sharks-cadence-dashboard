# Cadence Dashboard — Setup

## Planilha configurada
ID: `1i2Y6JVSweV5E67niICGsfZ0cAqy9tox8DZ8V3OBBgLo`

## Formato esperado da planilha

| A - Data | B - Vendedor | C - Contatos | D - Ligações | E - Emails | F - LinkedIn | G - Reuniões Agend. | H - Reuniões Real. | I - Propostas | J - Fechamentos | K - Meta |
|----------|-------------|------------|------------|----------|------------|-------------------|-----------------|------------|----------------|-------|
| 2026-04-21 | Ana Silva | 20 | 15 | 10 | 8 | 5 | 4 | 3 | 1 | 10 |

A **primeira linha** deve ser o cabeçalho (é ignorada automaticamente).

## Passo 1 — Ativar a API do Google Sheets

1. Acesse: https://console.cloud.google.com/
2. Crie um projeto (ou use um existente)
3. Ative a **Google Sheets API** e **Google Drive API**
4. Vá em **IAM & Admin → Service Accounts**
5. Crie uma Service Account → gere uma chave JSON
6. Salve o arquivo como `credentials.json` na pasta `cadence-dashboard/`

## Passo 2 — Compartilhar a planilha

Abra sua planilha → Compartilhar → cole o email da Service Account (ex: `dashboard@projeto.iam.gserviceaccount.com`) com permissão de **Leitor**.

## Passo 3 — Configurar (opcional)

Copie `.env.example` para `.env` e ajuste:
- `SHEET_NAME` — nome da aba (padrão: "Fluxo de Cadência")
- `TEAM_MEMBERS` — nomes separados por vírgula (se quiser filtrar)
- `POLL_INTERVAL` — intervalo de atualização em segundos (padrão: 30)
- Colunas: se sua planilha tiver ordem diferente, ajuste os `COL_*`

## Passo 4 — Iniciar

```bash
# Windows — dê duplo clique em:
start.bat

# Ou via terminal:
pip install -r requirements.txt
python app.py
```

Acesse: **http://localhost:8000**

## Modo Demo

Sem `credentials.json`, o dashboard roda com **dados de exemplo** mostrando 8 vendedores fictícios. A badge **MODO DEMO** aparece no header.
