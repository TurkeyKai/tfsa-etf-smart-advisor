"""FastAPI Backend Server for Quantitive Research Terminal."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .pipeline import DATA_DIR, ROOT_DIR, load_config, run_full_pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Quantitive Research Terminal", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

WEB_DIR = ROOT_DIR / "web"
STATE_PATH = DATA_DIR / "signals" / "dashboard_state.json"

app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


class WeightsPayload(BaseModel):
    weights: Dict[str, float]


def _load_or_build_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return run_full_pipeline(use_cached_prices=True)


@app.get("/")
def index():
    return FileResponse(str(WEB_DIR / "index.html"))


@app.get("/api/state")
def get_state():
    return _load_or_build_state()


@app.post("/api/refresh")
def refresh_live():
    """Fetch fresh live prices (Yahoo Finance + Eastmoney) and news, recompute all factors & signals."""
    try:
        state = run_full_pipeline(use_cached_prices=False)
        return {"status": "ok", "updated_at": state["updated_at"], "state": state}
    except Exception as exc:
        logger.exception("Live refresh failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/recalculate")
def recalculate_with_weights(payload: WeightsPayload):
    """Instantly recompute cross-sectional rankings & Buy/Sell signals using custom factor weights."""
    try:
        state = run_full_pipeline(custom_weights=payload.weights, use_cached_prices=True)
        return {"status": "ok", "updated_at": state["updated_at"], "state": state}
    except Exception as exc:
        logger.exception("Recalculate failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/config")
def get_config():
    return load_config()


if __name__ == "__main__":
    import uvicorn

    cfg = load_config()
    host = cfg["app"].get("host", "127.0.0.1")
    port = int(cfg["app"].get("port", 8868))
    uvicorn.run("src.app:app", host=host, port=port, reload=False)
