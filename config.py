import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SPREADSHEET_ID = os.getenv("SPREADSHEET_ID", "1i2Y6JVSweV5E67niICGsfZ0cAqy9tox8DZ8V3OBBgLo")
    SHEET_NAME = os.getenv("SHEET_NAME", "Fluxo de Cadência")
    CREDENTIALS_FILE = os.getenv("CREDENTIALS_FILE", "credentials.json")
    POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", "30"))
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///dashboard.db")

    TEAM_MEMBERS_RAW = os.getenv("TEAM_MEMBERS", "")
    TEAM_MEMBERS = [m.strip() for m in TEAM_MEMBERS_RAW.split(",") if m.strip()] if TEAM_MEMBERS_RAW else []

    COL_DATE = int(os.getenv("COL_DATE", "0"))
    COL_NAME = int(os.getenv("COL_NAME", "1"))
    COL_CONTACTS = int(os.getenv("COL_CONTACTS", "2"))
    COL_CALLS = int(os.getenv("COL_CALLS", "3"))
    COL_EMAILS = int(os.getenv("COL_EMAILS", "4"))
    COL_LINKEDIN = int(os.getenv("COL_LINKEDIN", "5"))
    COL_MTG_SCHED = int(os.getenv("COL_MTG_SCHED", "6"))
    COL_MTG_DONE = int(os.getenv("COL_MTG_DONE", "7"))
    COL_PROPOSALS = int(os.getenv("COL_PROPOSALS", "8"))
    COL_SALES = int(os.getenv("COL_SALES", "9"))
    COL_GOAL = int(os.getenv("COL_GOAL", "10"))
