import csv
import io
import httpx
from config import Config

SPREADSHEET_ID = "1i2Y6JVSweV5E67niICGsfZ0cAqy9tox8DZ8V3OBBgLo"
PUBLIC_CSV_URL = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/export?format=csv"

# Rows in the real sheet
SUMMARY_VALUES_ROW = 2   # row index with: 18, 15, 9, 1, 1, 5, "5,56%"
SUMMARY_COLS = {"leads": 12, "diags": 13, "proposals": 14,
                "negotiations": 15, "closings": 16, "losts": 17, "conversion": 18}
HEADER_ROW = 5           # "Nome da Empresa, Sócio, Email, ..."
DATA_START_ROW = 6       # first lead row

# Columns in the data rows
COL_COMPANY  = 0
COL_CONTACT  = 1
COL_EMAIL    = 2
COL_PHONE    = 3
COL_SOURCE   = 4   # "Quem Marcou" — attributtion / SDR
COL_DOC      = 5

# All 18 pipeline stages with their column index
PIPELINE_STAGES = [
    (6,  "Adicionado no CRM"),
    (7,  "Apresentação Enviada"),
    (8,  "Confirmação Enviada"),
    (9,  "Diagnóstico Feito"),
    (10, "Mensagem Campeão 1"),
    (11, "Registrado no CRM 1"),
    (12, "Doc DIAG Preenchido"),
    (13, "Proposta Elaborada"),
    (14, "Confirmação Proposta"),
    (15, "Proposta Apresentada"),
    (16, "Mensagem Campeão 2"),
    (17, "Registrado no CRM 2"),
    (18, "Confirmação Negociação"),
    (19, "Negociação Iniciada"),
    (20, "Mensagem Campeão 3"),
    (21, "Contrato Formulado"),
    (22, "Registrado no CRM 3"),
    (23, "Contrato Assinado"),
]

DONE_VALUES  = {"realizado", "enviado", "efetuado"}
LOST_MARKER  = "lost"

# Grouping stages into 5 macro-phases
PHASE_MAP = {
    "Prospecção":  [6, 7, 8],
    "Diagnóstico": [9, 10, 11, 12],
    "Proposta":    [13, 14, 15, 16, 17],
    "Negociação":  [18, 19, 20],
    "Fechamento":  [21, 22, 23],
}

DEMO_LEADS = [
    {"company": "Empresa Alpha",   "contact": "Ana Lima",       "source": "Eduardo",    "email": "ana@alpha.com",    "phone": "11 9999-0001", "doc": "", "stages": {"Adicionado no CRM": "Realizado", "Apresentação Enviada": "Enviado", "Confirmação Enviada": "Enviado", "Diagnóstico Feito": "Efetuado", "Mensagem Campeão 1": "Enviado", "Registrado no CRM 1": "Realizado", "Doc DIAG Preenchido": "Realizado", "Proposta Elaborada": "Realizado", "Confirmação Proposta": "Enviado", "Proposta Apresentada": "Efetuado", "Mensagem Campeão 2": "Enviado", "Registrado no CRM 2": "Realizado", "Confirmação Negociação": "Enviado", "Negociação Iniciada": "Realizado", "Mensagem Campeão 3": "Enviado", "Contrato Formulado": "Realizado", "Registrado no CRM 3": "Realizado", "Contrato Assinado": "Efetuado"}},
    {"company": "Beta Engenharia", "contact": "Carlos Mendes",  "source": "Site",       "email": "c@beta.com",       "phone": "11 9999-0002", "doc": "", "stages": {"Adicionado no CRM": "Realizado", "Apresentação Enviada": "Enviado", "Confirmação Enviada": "Enviado", "Diagnóstico Feito": "Efetuado", "Mensagem Campeão 1": "Enviado", "Registrado no CRM 1": "Realizado", "Doc DIAG Preenchido": "Realizado", "Proposta Elaborada": "Realizado", "Confirmação Proposta": "Enviado", "Proposta Apresentada": "Efetuado", "Mensagem Campeão 2": "Enviado", "Registrado no CRM 2": "Realizado", "Confirmação Negociação": "Não Enviado", "Negociação Iniciada": "Lost",    "Mensagem Campeão 3": "", "Contrato Formulado": "", "Registrado no CRM 3": "", "Contrato Assinado": ""}},
    {"company": "Gama Consultoria","contact": "Fernanda Lima",  "source": "Instagram",  "email": "f@gama.com",       "phone": "11 9999-0003", "doc": "", "stages": {"Adicionado no CRM": "Realizado", "Apresentação Enviada": "Enviado", "Confirmação Enviada": "Enviado", "Diagnóstico Feito": "Efetuado", "Mensagem Campeão 1": "Enviado", "Registrado no CRM 1": "Realizado", "Doc DIAG Preenchido": "Realizado", "Proposta Elaborada": "Realizado", "Confirmação Proposta": "Enviado", "Proposta Apresentada": "Efetuado", "Mensagem Campeão 2": "Não Enviado", "Registrado no CRM 2": "", "Confirmação Negociação": "", "Negociação Iniciada": "",    "Mensagem Campeão 3": "", "Contrato Formulado": "", "Registrado no CRM 3": "", "Contrato Assinado": ""}},
    {"company": "Delta Tech",      "contact": "Roberto Costa",  "source": "Eduardo",    "email": "r@delta.com",      "phone": "11 9999-0004", "doc": "", "stages": {"Adicionado no CRM": "Realizado", "Apresentação Enviada": "Enviado", "Confirmação Enviada": "Enviado", "Diagnóstico Feito": "Efetuado", "Mensagem Campeão 1": "Enviado", "Registrado no CRM 1": "Realizado", "Doc DIAG Preenchido": "Realizado", "Proposta Elaborada": "Realizado", "Confirmação Proposta": "Enviado", "Proposta Apresentada": "Efetuado", "Mensagem Campeão 2": "Enviado", "Registrado no CRM 2": "Realizado", "Confirmação Negociação": "Enviado", "Negociação Iniciada": "Realizado", "Mensagem Campeão 3": "Enviado", "Contrato Formulado": "Realizado", "Registrado no CRM 3": "Realizado", "Contrato Assinado": ""}},
    {"company": "Epsilon Arq",     "contact": "Lucia Oliveira", "source": "Site",       "email": "l@eps.com",        "phone": "11 9999-0005", "doc": "", "stages": {"Adicionado no CRM": "Realizado", "Apresentação Enviada": "Enviado", "Confirmação Enviada": "Enviado", "Diagnóstico Feito": "Efetuado", "Mensagem Campeão 1": "Enviado", "Registrado no CRM 1": "Não Realizado", "Doc DIAG Preenchido": "", "Proposta Elaborada": "", "Confirmação Proposta": "", "Proposta Apresentada": "", "Mensagem Campeão 2": "", "Registrado no CRM 2": "", "Confirmação Negociação": "", "Negociação Iniciada": "",    "Mensagem Campeão 3": "", "Contrato Formulado": "", "Registrado no CRM 3": "", "Contrato Assinado": ""}},
]


def _is_done(val: str) -> bool:
    return val.strip().lower() in DONE_VALUES

def _is_lost(val: str) -> bool:
    return val.strip().lower() == LOST_MARKER

def _parse_stage_status(row: list, col: int) -> str:
    return row[col].strip() if col < len(row) else ""

def _parse_lead(row: list) -> dict | None:
    def col(i): return row[i].strip() if i < len(row) else ""

    company = col(COL_COMPANY)
    if not company:
        return None

    stages = {}
    for col_idx, stage_name in PIPELINE_STAGES:
        stages[stage_name] = _parse_stage_status(row, col_idx)

    is_lost = any(_is_lost(v) for v in stages.values())
    is_closed = _is_done(stages.get("Contrato Assinado", ""))

    # Find furthest completed stage
    furthest_stage = ""
    furthest_idx = -1
    for i, (_, stage_name) in enumerate(PIPELINE_STAGES):
        if _is_done(stages.get(stage_name, "")):
            furthest_stage = stage_name
            furthest_idx = i

    # Determine current macro-phase
    phase = "Prospecção"
    for phase_name, col_indices in PHASE_MAP.items():
        for col_idx in col_indices:
            stage_name = next((s for c, s in PIPELINE_STAGES if c == col_idx), "")
            if _is_done(stages.get(stage_name, "")) or _is_lost(stages.get(stage_name, "")):
                phase = phase_name

    done_count  = sum(1 for v in stages.values() if _is_done(v))
    total_stages = len(PIPELINE_STAGES)

    return {
        "company": company,
        "contact": col(COL_CONTACT),
        "email": col(COL_EMAIL),
        "phone": col(COL_PHONE),
        "source": col(COL_SOURCE),
        "doc": col(COL_DOC),
        "stages": stages,
        "is_lost": is_lost,
        "is_closed": is_closed,
        "furthest_stage": furthest_stage,
        "furthest_idx": furthest_idx,
        "phase": phase if not is_lost else "Lost",
        "progress_pct": round(done_count / total_stages * 100),
        "done_count": done_count,
    }


class SheetsService:
    def __init__(self):
        self._last_raw: list[list] = []
        self._demo_mode = False
        self._source = "unknown"

    def _fetch_csv(self) -> list[list] | None:
        try:
            resp = httpx.get(PUBLIC_CSV_URL, follow_redirects=True, timeout=15)
            if resp.status_code == 200 and len(resp.text) > 50:
                rows = list(csv.reader(io.StringIO(resp.text)))
                if len(rows) > HEADER_ROW:
                    return rows
        except Exception as e:
            print(f"[Sheets] fetch error: {e}")
        return None

    def _fetch_gspread(self) -> list[list] | None:
        import os
        if not os.path.exists(Config.CREDENTIALS_FILE):
            return None
        try:
            import gspread
            from google.oauth2.service_account import Credentials
            creds = Credentials.from_service_account_file(
                Config.CREDENTIALS_FILE,
                scopes=["https://www.googleapis.com/auth/spreadsheets.readonly",
                        "https://www.googleapis.com/auth/drive.readonly"]
            )
            client = gspread.authorize(creds)
            sh = client.open_by_key(SPREADSHEET_ID)
            ws = sh.get_worksheet(0)
            return ws.get_all_values()
        except Exception as e:
            print(f"[Sheets] gspread error: {e}")
            return None

    def get_raw_rows(self) -> list[list]:
        rows = self._fetch_csv()
        if rows:
            self._last_raw = rows
            self._demo_mode = False
            self._source = "Google Sheets (CSV público)"
            print(f"[Sheets] {len(rows)} linhas via CSV público")
            return rows
        rows = self._fetch_gspread()
        if rows:
            self._last_raw = rows
            self._demo_mode = False
            self._source = "Google Sheets (API)"
            return rows
        if self._last_raw:
            return self._last_raw
        self._demo_mode = True
        self._source = "demo"
        return []

    def get_sheet_data(self) -> dict:
        rows = self.get_raw_rows()

        if not rows or self._demo_mode:
            return {"summary": {}, "leads": DEMO_LEADS, "demo": True}

        # Parse summary from row 2
        summary = {}
        if len(rows) > SUMMARY_VALUES_ROW:
            sr = rows[SUMMARY_VALUES_ROW]
            def sv(col):
                try:
                    raw = sr[col].strip().replace(",", ".").replace("%","")
                    return float(raw) if "." in raw else int(raw)
                except Exception:
                    return 0
            summary = {
                "leads":        sv(SUMMARY_COLS["leads"]),
                "diags":        sv(SUMMARY_COLS["diags"]),
                "proposals":    sv(SUMMARY_COLS["proposals"]),
                "negotiations": sv(SUMMARY_COLS["negotiations"]),
                "closings":     sv(SUMMARY_COLS["closings"]),
                "losts":        sv(SUMMARY_COLS["losts"]),
                "conversion":   sv(SUMMARY_COLS["conversion"]),
            }

        # Parse lead rows
        leads = []
        if len(rows) > DATA_START_ROW:
            for row in rows[DATA_START_ROW:]:
                if not any(cell.strip() for cell in row):
                    continue
                lead = _parse_lead(row)
                if lead:
                    leads.append(lead)

        return {"summary": summary, "leads": leads, "demo": False}

    @property
    def is_demo(self) -> bool:
        return self._demo_mode

    @property
    def source(self) -> str:
        return self._source
