import asyncio
import json
from datetime import datetime
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
import uvicorn

from sheets_service import SheetsService
from database import DatabaseService
from analyzer import analyze
from config import Config

sheets = SheetsService()
db = DatabaseService()
_last_analysis: dict = {}


class ConnectionManager:
    def __init__(self):
        self.connections: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.connections.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.connections:
            self.connections.remove(ws)

    async def broadcast(self, data: dict):
        # Exclude individual lead details from broadcast to keep payload small
        payload = {k: v for k, v in data.items() if k != "leads"}
        msg = json.dumps({"type": "update", "data": payload}, default=str)
        dead = []
        for ws in self.connections:
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


async def poll_loop():
    while True:
        global _last_analysis
        try:
            sheet_data = await asyncio.to_thread(sheets.get_sheet_data)
            prev = db.get_last_snapshot()
            analysis = analyze(sheet_data, prev)
            analysis["demo_mode"] = sheets.is_demo
            analysis["source"] = sheets.source
            _last_analysis = analysis

            # Save snapshot (without full lead list)
            snap_data = {k: v for k, v in analysis.items() if k != "leads"}
            snap_data["totals"] = analysis["totals"]
            db.save_snapshot(snap_data)

            await manager.broadcast(analysis)
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] "
                f"{len(analysis.get('leads', []))} leads | "
                f"fechamentos: {analysis['totals'].get('closings', 0)} | "
                f"clientes WS: {len(manager.connections)}"
            )
        except Exception as e:
            print(f"[poll] Erro: {e}")
            import traceback; traceback.print_exc()
        await asyncio.sleep(Config.POLL_INTERVAL)


@asynccontextmanager
async def lifespan(app: FastAPI):
    asyncio.create_task(poll_loop())
    yield


app = FastAPI(title="Cadence Dashboard — Sharks", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def root():
    with open("static/index.html", encoding="utf-8") as f:
        return f.read()


@app.get("/api/dashboard")
async def get_dashboard():
    global _last_analysis
    if not _last_analysis:
        sheet_data = await asyncio.to_thread(sheets.get_sheet_data)
        prev = db.get_last_snapshot()
        _last_analysis = analyze(sheet_data, prev)
        _last_analysis["demo_mode"] = sheets.is_demo
        _last_analysis["source"] = sheets.source
        db.save_snapshot(_last_analysis)
    # Return full analysis including leads
    return _last_analysis


@app.get("/api/leads")
async def get_leads():
    return _last_analysis.get("leads", [])


@app.get("/api/history")
async def get_history(limit: int = 30):
    return db.get_history(limit=limit)


@app.post("/api/refresh")
async def force_refresh():
    global _last_analysis
    try:
        sheet_data = await asyncio.to_thread(sheets.get_sheet_data)
        prev = db.get_last_snapshot()
        analysis = analyze(sheet_data, prev)
        analysis["demo_mode"] = sheets.is_demo
        analysis["source"] = sheets.source
        _last_analysis = analysis
        db.save_snapshot(analysis)
        await manager.broadcast(analysis)
        return {"status": "ok", "leads": len(analysis.get("leads", [])), "source": sheets.source}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Objections ────────────────────────────────────────────────
@app.get("/api/objections")
async def list_objections(category: str = ""):
    return db.get_objections(category or None)


@app.post("/api/objections")
async def create_objection(data: dict = Body(...)):
    if not data.get("text", "").strip():
        raise HTTPException(status_code=400, detail="Campo 'text' obrigatório")
    return db.create_objection(data)


@app.put("/api/objections/{obj_id}")
async def update_objection(obj_id: int, data: dict = Body(...)):
    result = db.update_objection(obj_id, data)
    if not result:
        raise HTTPException(status_code=404, detail="Objeção não encontrada")
    return result


@app.delete("/api/objections/{obj_id}")
async def delete_objection(obj_id: int):
    if not db.delete_objection(obj_id):
        raise HTTPException(status_code=404, detail="Objeção não encontrada")
    return {"status": "deleted"}


@app.post("/api/objections/{obj_id}/upvote")
async def upvote_objection(obj_id: int):
    result = db.upvote_objection(obj_id)
    if not result:
        raise HTTPException(status_code=404, detail="Objeção não encontrada")
    return result


# ── WebSocket ─────────────────────────────────────────────────
@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await manager.connect(ws)
    if _last_analysis:
        payload = {k: v for k, v in _last_analysis.items() if k != "leads"}
        await ws.send_text(json.dumps({"type": "update", "data": payload}, default=str))
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(ws)


if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=False)
