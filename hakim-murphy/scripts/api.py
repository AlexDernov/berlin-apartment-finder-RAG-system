# scripts/api.py
# pip install fastapi uvicorn
from fastapi import FastAPI
from pydantic import BaseModel
from nlp_rules import load_canonical, parse_text
import os

CANON = os.getenv("CANON_PATH", "data/berlin_districts_canonical.csv")
_, CANON_IDX = load_canonical(CANON)

app = FastAPI(title="Berlin NLP Parser")

class Inp(BaseModel):
    text: str

@app.post("/parse")
def parse(inp: Inp):
    return parse_text(inp.text, CANON_IDX)

@app.get("/health")
def health():
    return {"status":"ok"}
