import os
import re
import json
import uuid
from datetime import datetime
from typing import Dict, Any, List, Tuple

NUMBER_WORDS = {
    "one": 1, "ek": 1, "two": 2, "do": 2, "don": 2,
    "three": 3, "teen": 3, "tin": 3, "four": 4, "char": 4, "chaar": 4,
    "five": 5, "paanch": 5, "panch": 5, "six": 6, "chhe": 6,
    "seven": 7, "saat": 7, "eight": 8, "aath": 8, "nine": 9, "nau": 9,
    "ten": 10, "das": 10, "twelve": 12, "barah": 12, "fifteen": 15, "pandrah": 15,
    "twenty": 20, "bees": 20, "thirty": 30, "fifty": 50, "pachas": 50, "hundred": 100, "sau": 100,
}


def _normalize(text: str) -> str:
    out = text.lower()
    out = re.sub(r"₹|rs\.?|rupees?|rupaiye|rupaya", " rs ", out)
    for word, val in NUMBER_WORDS.items():
        out = re.sub(rf"\b{word}\b", str(val), out)
    return out


def _detect_status_mode(seg: str) -> Tuple[str, str]:
    s = seg.lower()
    mode, status = "Pending", "Pending"
    if re.search(r"\b(upi|gpay|google pay|phonepe|paytm|qr)\b", s):
        mode, status = "UPI", "Paid"
    elif re.search(r"\b(cash|nagad|rokda)\b", s):
        mode, status = "Cash", "Paid"
    elif re.search(r"\b(card|debit|credit)\b", s):
        mode, status = "Card", "Paid"

    if re.search(r"\b(paid|de diya|bhej diya|mil gaya|clear|done)\b", s):
        status = "Paid"
        if mode == "Pending":
            mode = "UPI"
    if re.search(r"\b(pending|udhaar|udhar|baaki|baki|due)\b", s):
        status, mode = "Pending", "Pending"
    return status, mode


def _extract_party(seg: str) -> str:
    m = re.search(r"\b([a-z]+\s+(?:sir|ji|bhai|tai|madam|mam))\b", seg, re.I)
    if m:
        return " ".join(w.capitalize() for w in m.group(1).split())
    m2 = re.search(r"\b(?:for|to|ka|ki|ke)\s+([a-z]+)(?=\s+(?:paid|pending|upi|cash|udhaar|baaki|at|rs|$|,|;))", seg, re.I)
    if m2 and m2.group(1).lower() not in {"rs", "each", "upi", "cash", "paid", "pending", "total"}:
        return m2.group(1).capitalize()
    return "Walk-in Customer"


def _extract_item(seg: str, qty_s: str = "", price_s: str = "") -> str:
    cleaned = re.sub(r"\b(add|daalo|likh lo|entry karo|please|aur|and|the|a|an)\b", " ", seg, flags=re.I)
    cleaned = re.sub(r"\b(paid|pending|udhaar|udhar|baaki|baki|via|by|in|at|each|per|rs|rupees?)\b", " ", cleaned, flags=re.I)
    cleaned = re.sub(r"\b(upi|gpay|phonepe|paytm|cash|card|nagad)\b", " ", cleaned, flags=re.I)
    cleaned = re.sub(r"\b(?:for|to|ka|ki|ke)\s+[a-z]+(?:\s+(?:sir|ji|bhai|tai|madam|mam))?\b", " ", cleaned, flags=re.I)
    if qty_s:
        cleaned = re.sub(rf"\b{re.escape(qty_s)}\b", " ", cleaned)
    if price_s:
        cleaned = re.sub(rf"\b{re.escape(price_s)}\b", " ", cleaned)
    cleaned = re.sub(r"[^a-zA-Z\s-]", " ", cleaned)
    words = [w.capitalize() for w in cleaned.split()][:3]
    return " ".join(words) if words else "General Item"


def parse_deterministic(utterance: str, existing_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    norm = _normalize(utterance.strip())
    if not norm:
        return {"action": "unknown", "summaryMessage": "No speech detected.", "rows": []}

    # Delete
    if re.search(r"\b(delete|remove|hatao|mita do|cancel)\b", norm):
        tokens = [w for w in re.sub(r"\b(delete|remove|hatao|mita do|cancel|row|item|the)\b", " ", norm).split() if len(w) > 2]
        for r in existing_rows:
            if any(t in r["item"].lower() or t in r["party"].lower() for t in tokens):
                return {"action": "delete", "targetId": r["id"], "summaryMessage": f"Deleted {r['item']} ({r['party']}).", "rows": [r]}

    # Update
    if re.search(r"\b(change|update|badlo|modify|mark|set)\b", norm) and existing_rows:
        nums = [float(x) for x in re.findall(r"\b(\d+(?:\.\d+)?)\b", norm)]
        mark_paid = bool(re.search(r"\b(paid|de diya|bhej diya|clear|done)\b", norm)) and "pending" not in norm
        mark_pending = bool(re.search(r"\b(pending|udhaar|udhar|baaki|baki)\b", norm))

        target = existing_rows[-1]
        for r in existing_rows:
            if any(tok in norm for tok in (r["item"] + " " + r["party"]).lower().split() if len(tok) > 2):
                target = r
                break

        updates: Dict[str, Any] = {}
        if mark_paid:
            updates["status"] = "Paid"
            updates["mode"] = "Cash" if "cash" in norm else "UPI"
        elif mark_pending:
            updates["status"] = "Pending"
            updates["mode"] = "Pending"
        if nums and not mark_paid and not mark_pending:
            if re.search(r"\b(price|rate|bhav|rs)\b", norm):
                updates["unit_price"] = nums[-1]
            else:
                updates["qty"] = nums[-1]

        return {
            "action": "update",
            "targetId": target["id"],
            "updates": updates,
            "summaryMessage": f"Updated {target['item']} ({target['party']}).",
            "rows": [],
        }

    # Add batch rows
    clauses = [c.strip() for c in re.split(r"(?:;|\band then\b|\baur\b(?=\s+\d)|\band\b(?=\s+\d))", norm) if c.strip()]
    new_rows = []
    now_str = datetime.now().strftime("%I:%M %p")

    for clause in clauses:
        at_m = re.search(r"(\d+(?:\.\d+)?)\s+([a-z][a-z\s-]{1,30}?)\s+(?:at|@|for|rs|rupees?)\s+(\d+(?:\.\d+)?)", clause)
        nums = re.findall(r"\b(\d+(?:\.\d+)?)\b", clause)

        if at_m:
            qty, price = float(at_m.group(1)), float(at_m.group(3))
            item = _extract_item(clause, at_m.group(1), at_m.group(3))
        elif len(nums) >= 2:
            qty, price = float(nums[0]), float(nums[1])
            item = _extract_item(clause, nums[0], nums[1])
        elif len(nums) == 1:
            qty = float(nums[0])
            item = _extract_item(clause, nums[0])
            return {
                "action": "clarify",
                "clarificationQuestion": f"What is the unit price for {int(qty) if qty.is_integer() else qty} {item}?",
                "summaryMessage": f"Heard {item}, but need the unit price.",
                "rows": [],
            }
        else:
            continue

        status, mode = _detect_status_mode(clause)
        party = _extract_party(clause)
        new_rows.append({
            "id": str(uuid.uuid4())[:8],
            "item": item,
            "qty": qty,
            "unit_price": price,
            "total": round(qty * price, 2),
            "party": party,
            "status": status,
            "mode": mode,
            "created_at": now_str,
        })

    if new_rows:
        return {
            "action": "add",
            "rows": new_rows,
            "summaryMessage": f"Added {len(new_rows)} row(s) successfully.",
        }

    return {
        "action": "unknown",
        "rows": [],
        "summaryMessage": 'Could not parse quantity and price. Try: "Add 12 notebooks at 45 rupees each for Sharma Sir, paid via UPI".',
    }


def parse_with_optional_llm(utterance: str, existing_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return parse_deterministic(utterance, existing_rows)

    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
        prompt = f"""You are a strict JSON parser for an Indian voice-to-invoice app.
Existing rows: {json.dumps(existing_rows[-10:])}
User said: "{utterance}"
Return ONLY valid JSON with keys:
- action: "add" | "update" | "delete" | "clarify" | "unknown"
- summaryMessage: short string
- clarificationQuestion: optional string if price is missing
- targetId: optional string (for update/delete)
- updates: optional object (qty, unit_price, status, mode)
- rows: array of {{item, qty, unit_price, party, status, mode}} (for add)
"""
        resp = model.generate_content(prompt)
        raw = resp.text.strip().removeprefix("```json").removesuffix("```").strip()
        data = json.loads(raw)
        if data.get("action") == "add":
            now_str = datetime.now().strftime("%I:%M %p")
            for r in data.get("rows", []):
                r["id"] = str(uuid.uuid4())[:8]
                r["total"] = round(float(r["qty"]) * float(r["unit_price"]), 2)
                r["created_at"] = now_str
        return data
    except Exception:
        return parse_deterministic(utterance, existing_rows)
