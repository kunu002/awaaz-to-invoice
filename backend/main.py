import csv
import io
import uuid
from datetime import datetime
from typing import Optional
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

import database as db
from parser import parse_with_optional_llm

load_dotenv()
db.init_db()

app = FastAPI(title="Awaaz-to-Invoice Backend", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class VoiceRequest(BaseModel):
    utterance: str


class RowUpdate(BaseModel):
    item: Optional[str] = None
    qty: Optional[float] = None
    unit_price: Optional[float] = None
    party: Optional[str] = None
    status: Optional[str] = None
    mode: Optional[str] = None


class ManualRow(BaseModel):
    item: str = "New item"
    qty: float = 1
    unit_price: float = 0
    party: str = "Walk-in Customer"


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "awaaz-to-invoice-backend"}


@app.get("/api/rows")
def get_rows():
    rows = db.list_rows()
    grand_total = round(sum(r["total"] for r in rows), 2)
    paid_total = round(sum(r["total"] for r in rows if r["status"] == "Paid"), 2)
    pending_total = round(sum(r["total"] for r in rows if r["status"] == "Pending"), 2)
    return {
        "rows": rows,
        "summary": {
            "count": len(rows),
            "grandTotal": grand_total,
            "paidTotal": paid_total,
            "pendingTotal": pending_total,
        },
    }


@app.post("/api/voice/parse")
def parse_voice(req: VoiceRequest):
    existing = db.list_rows()
    result = parse_with_optional_llm(req.utterance, existing)
    action = result.get("action")

    if action == "add":
        inserted = [db.insert_row(r) for r in result.get("rows", [])]
        result["rows"] = inserted
    elif action == "update" and result.get("targetId"):
        updated = db.update_row(result["targetId"], result.get("updates", {}))
        if updated:
            result["rows"] = [updated]
    elif action == "delete" and result.get("targetId"):
        db.delete_row(result["targetId"])

    return {**result, "ledger": get_rows()}


@app.patch("/api/rows/{row_id}")
def patch_row(row_id: str, payload: RowUpdate):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updated = db.update_row(row_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Row not found")
    return updated


@app.post("/api/rows/manual")
def create_manual_row(payload: ManualRow):
    row = {
        "id": str(uuid.uuid4())[:8], "item": payload.item,
        "qty": payload.qty, "unit_price": payload.unit_price,
        "total": round(payload.qty * payload.unit_price, 2),
        "party": payload.party, "status": "Pending", "mode": "Pending",
        "created_at": datetime.now().strftime("%I:%M %p"),
    }
    return db.insert_row(row)


@app.delete("/api/rows/{row_id}")
def remove_row(row_id: str):
    if not db.delete_row(row_id):
        raise HTTPException(status_code=404, detail="Row not found")
    return {"deleted": True, "id": row_id}


@app.delete("/api/rows")
def clear_all():
    db.clear_rows()
    return {"cleared": True}


@app.get("/api/export/csv")
def export_csv():
    rows = db.list_rows()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Item", "Qty", "Unit Price (INR)", "Total (INR)", "Party", "Status", "Mode", "Time"])
    for r in rows:
        writer.writerow([r["id"], r["item"], r["qty"], r["unit_price"], r["total"], r["party"], r["status"], r["mode"], r["created_at"]])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=awaaz-invoice-ledger.csv"},
    )
