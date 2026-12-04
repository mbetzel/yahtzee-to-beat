"""FastAPI app. Rules authority for the web SPA; bots act server-side."""

from fastapi import FastAPI

from engine import RULES_VERSION
from engine.bots import BOTS

app = FastAPI(title="Yahtzee to Beat")


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "rules": RULES_VERSION, "bots": sorted(BOTS)}
