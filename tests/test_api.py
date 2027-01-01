"""Çalıştırma: python -m tests.test_api   (geçmişi geçici bir veritabanında tutar)"""
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

import backend.main as m

m.DB = Path(tempfile.mkdtemp()) / "t.db"
m.db("CREATE TABLE history(id INTEGER PRIMARY KEY, time TEXT, query TEXT, is_attack INTEGER, confidence REAL, severity TEXT)")
c = TestClient(m.app)

a = c.post("/api/analyze", json={"query": "' OR 1=1 --"}).json()
assert a["is_attack"] and a["findings"], a
s = c.post("/api/analyze", json={"query": "o'brien"}).json()
assert not s["is_attack"], s
assert c.post("/api/quick-check", json={"query": "1' union select null--"}).json()["level"] == "danger"
assert c.post("/api/quick-check", json={"query": "merhaba"}).json()["level"] == "safe"
assert len(c.get("/api/history").json()) == 2
assert len(c.get("/api/history?result=attack").json()) == 1
assert len(c.get("/api/history?q=BRIEN").json()) == 1
assert c.post("/api/analyze", json={"query": ""}).status_code == 422
c.delete("/api/history")
assert c.get("/api/history").json() == []
assert len(c.get("/api/models").json()["models"]) >= 3
assert c.get("/").status_code == 200
print("TÜM TESTLER GEÇTİ")
