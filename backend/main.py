"""SQL Injection tespit servisi. Çalıştırma:  uvicorn backend.main:app"""
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import joblib
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from sqli.preprocess import normalize
from sqli.rules import scan, severity

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "history.db"
best = joblib.load(ROOT / "models/best_model.joblib")
quick = joblib.load(ROOT / "models/quick_model.joblib")
metrics = json.loads((ROOT / "models/metrics.json").read_text(encoding="utf-8"))


def db(sql, params=()):
    with closing(sqlite3.connect(DB)) as con, con:
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute(sql, params).fetchall()]


db("""CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, time TEXT, query TEXT,
      is_attack INTEGER, confidence REAL, severity TEXT)""")

app = FastAPI(title="SQLi Tespit Servisi")


class Input(BaseModel):
    query: str = Field(min_length=1, max_length=5000)


def proba(model, text):
    return float(model.predict_proba([text])[0, 1])


@app.post("/api/analyze")
def analyze(body: Input):
    text = normalize(body.query)
    p = proba(best, text) if text else 0.0
    attack = p >= 0.5
    findings = scan(text)
    # Bir unsurun etkisi: o parça silinince saldırı olasılığı ne kadar düşüyor?
    for f in findings:
        rest = text[:f["start"]] + " " + text[f["end"]:]
        f["impact"] = round(p - proba(best, normalize(rest)), 3)
    result = {"query": body.query, "normalized": text, "is_attack": attack, "attack_probability": p,
              "confidence": p if attack else 1 - p, "severity": severity(attack, p, findings),
              "findings": findings, "model": metrics["best"]}
    db("INSERT INTO history(time,query,is_attack,confidence,severity) VALUES(?,?,?,?,?)",
       (datetime.now().isoformat(timespec="seconds"), body.query, int(attack), result["confidence"], result["severity"]))
    return result


@app.post("/api/quick-check")
def quick_check(body: Input):
    """Yazarken ön değerlendirme: kurallar + hafif Naive Bayes, geçmişe kaydedilmez."""
    text = normalize(body.query)
    findings = scan(text)
    weight = max((f["weight"] for f in findings), default=0)
    p = proba(quick, text) if len(text) >= 4 else 0.0
    # Naive Bayes tek başına çok yanlış alarm verdiği için eşiği yüksek tutulur
    level = "danger" if weight >= 3 or (weight >= 2 and p >= 0.5) else "warn" if weight or p >= 0.97 else "safe"
    return {"level": level, "signals": [f["name"] for f in findings]}


@app.get("/api/history")
def history(q: str = "", result: str = Query("all", pattern="^(all|attack|safe)$")):
    sql, params = "SELECT * FROM history WHERE instr(lower(query), lower(?)) > 0", [q]
    if not q:
        sql, params = "SELECT * FROM history WHERE 1", []
    if result != "all":
        sql += " AND is_attack = ?"
        params.append(int(result == "attack"))
    return db(sql + " ORDER BY id DESC", params)


@app.delete("/api/history")
def clear_history():
    db("DELETE FROM history")
    return {"cleared": True}


@app.get("/api/models")
def models():
    return metrics


@app.get("/")
def index():
    return FileResponse(ROOT / "frontend/index.html")
