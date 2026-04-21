import json
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text
from sqlalchemy.orm import declarative_base, sessionmaker
from config import Config

engine = create_engine(Config.DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class AnalysisSnapshot(Base):
    __tablename__ = "snapshots"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    total_contacts = Column(Integer, default=0)
    total_calls = Column(Integer, default=0)
    total_emails = Column(Integer, default=0)
    total_linkedin = Column(Integer, default=0)
    total_mtg_sched = Column(Integer, default=0)
    total_mtg_done = Column(Integer, default=0)
    total_proposals = Column(Integer, default=0)
    total_sales = Column(Integer, default=0)
    team_data = Column(Text, default="{}")
    insights = Column(Text, default="[]")


class Objection(Base):
    __tablename__ = "objections"
    id = Column(Integer, primary_key=True, index=True)
    text = Column(Text, nullable=False)
    category = Column(String, default="Outros")
    frequency = Column(Integer, default=1)
    response = Column(Text, default="")
    reported_by = Column(String, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


class ConfigStore(Base):
    __tablename__ = "config_store"
    id = Column(Integer, primary_key=True, index=True)
    key = Column(String, unique=True, index=True)
    value = Column(Text)


Base.metadata.create_all(bind=engine)


def _row_to_dict(r: AnalysisSnapshot) -> dict:
    return {
        "id": r.id,
        "timestamp": r.timestamp.isoformat(),
        "totals": {
            "contacts": r.total_contacts,
            "calls": r.total_calls,
            "emails": r.total_emails,
            "linkedin": r.total_linkedin,
            "meetings_scheduled": r.total_mtg_sched,
            "meetings_done": r.total_mtg_done,
            "proposals": r.total_proposals,
            "sales": r.total_sales,
        },
        "team": json.loads(r.team_data),
        "insights": json.loads(r.insights),
    }


def _obj_to_dict(o: Objection) -> dict:
    return {
        "id": o.id,
        "text": o.text,
        "category": o.category,
        "frequency": o.frequency,
        "response": o.response,
        "reported_by": o.reported_by,
        "created_at": o.created_at.isoformat(),
        "updated_at": o.updated_at.isoformat(),
    }


class DatabaseService:
    # ── Snapshots ────────────────────────────────────────────
    def save_snapshot(self, analysis: dict) -> None:
        db = SessionLocal()
        try:
            t = analysis.get("totals", {})
            db.add(AnalysisSnapshot(
                total_contacts=t.get("contacts", 0),
                total_calls=t.get("calls", 0),
                total_emails=t.get("emails", 0),
                total_linkedin=t.get("linkedin", 0),
                total_mtg_sched=t.get("meetings_scheduled", 0),
                total_mtg_done=t.get("meetings_done", 0),
                total_proposals=t.get("proposals", 0),
                total_sales=t.get("sales", 0),
                team_data=json.dumps(analysis.get("team", {})),
                insights=json.dumps(analysis.get("insights", [])),
            ))
            db.commit()
        finally:
            db.close()

    def get_history(self, limit: int = 50) -> list:
        db = SessionLocal()
        try:
            rows = db.query(AnalysisSnapshot).order_by(
                AnalysisSnapshot.timestamp.desc()
            ).limit(limit).all()
            return [_row_to_dict(r) for r in rows]
        finally:
            db.close()

    def get_last_snapshot(self) -> dict | None:
        db = SessionLocal()
        try:
            row = db.query(AnalysisSnapshot).order_by(
                AnalysisSnapshot.timestamp.desc()
            ).first()
            return _row_to_dict(row) if row else None
        finally:
            db.close()

    # ── Objections ────────────────────────────────────────────
    def get_objections(self, category: str | None = None) -> list:
        db = SessionLocal()
        try:
            q = db.query(Objection)
            if category and category != "Todos":
                q = q.filter(Objection.category == category)
            rows = q.order_by(Objection.frequency.desc()).all()
            return [_obj_to_dict(o) for o in rows]
        finally:
            db.close()

    def create_objection(self, data: dict) -> dict:
        db = SessionLocal()
        try:
            obj = Objection(
                text=data["text"],
                category=data.get("category", "Outros"),
                frequency=int(data.get("frequency", 1)),
                response=data.get("response", ""),
                reported_by=data.get("reported_by", ""),
            )
            db.add(obj)
            db.commit()
            db.refresh(obj)
            return _obj_to_dict(obj)
        finally:
            db.close()

    def update_objection(self, obj_id: int, data: dict) -> dict | None:
        db = SessionLocal()
        try:
            obj = db.query(Objection).filter(Objection.id == obj_id).first()
            if not obj:
                return None
            for field in ("text", "category", "frequency", "response", "reported_by"):
                if field in data:
                    setattr(obj, field, data[field])
            obj.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(obj)
            return _obj_to_dict(obj)
        finally:
            db.close()

    def delete_objection(self, obj_id: int) -> bool:
        db = SessionLocal()
        try:
            obj = db.query(Objection).filter(Objection.id == obj_id).first()
            if not obj:
                return False
            db.delete(obj)
            db.commit()
            return True
        finally:
            db.close()

    def upvote_objection(self, obj_id: int) -> dict | None:
        db = SessionLocal()
        try:
            obj = db.query(Objection).filter(Objection.id == obj_id).first()
            if not obj:
                return None
            obj.frequency += 1
            obj.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(obj)
            return _obj_to_dict(obj)
        finally:
            db.close()

    # ── Config ───────────────────────────────────────────────
    def save_config(self, key: str, value: str) -> None:
        db = SessionLocal()
        try:
            existing = db.query(ConfigStore).filter(ConfigStore.key == key).first()
            if existing:
                existing.value = value
            else:
                db.add(ConfigStore(key=key, value=value))
            db.commit()
        finally:
            db.close()

    def get_config(self, key: str, default: str = "") -> str:
        db = SessionLocal()
        try:
            row = db.query(ConfigStore).filter(ConfigStore.key == key).first()
            return row.value if row else default
        finally:
            db.close()
