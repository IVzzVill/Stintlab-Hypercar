"""FastAPI interface to the strategy engine."""
from collections import Counter
from contextlib import asynccontextmanager
from uuid import uuid4
import numpy as np
from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from src.engine.models import RaceConfig, Strategy
from src.engine.simulator import compare, simulate
from .database import Base, engine, get_session
from .db_models import Run

MODEL_VERSION = "0.1.0"
WARNING = "Illustrative model; not a complete or validated representation of FIA regulations."

class BoundedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config: RaceConfig

    @field_validator("config")
    @classmethod
    def limit_work(cls, config: RaceConfig) -> RaceConfig:
        # Bound the public API's event generation and lap count, without changing the engine.
        if config.base_lap_s < 30 or config.traffic_interval_s < 1:
            raise ValueError("Lap and traffic intervals are below API limits")
        if max(config.sc_rate_per_hour, config.slow_zone_rate_per_hour, config.fcy_rate_per_hour) > 5:
            raise ValueError("Neutralisation rate exceeds API limit")
        return config

class SimulateRequest(BoundedRequest):
    strategy: Strategy

class CompareRequest(BoundedRequest):
    strategy_a: Strategy
    strategy_b: Strategy

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    yield

app = FastAPI(title="StintLab Hypercar API", version=MODEL_VERSION, lifespan=lifespan)

def summarize(rows: list[dict]) -> dict:
    """Group finish times by distance to avoid comparing different lap counts."""
    grouped = {}
    for lap in sorted({x["laps"] for x in rows}):
        values = [x["finish_s"] for x in rows if x["laps"] == lap]
        grouped[str(lap)] = {"count": len(values), "mean_s": float(np.mean(values)), "p10_s": float(np.percentile(values, 10)), "p50_s": float(np.percentile(values, 50)), "p90_s": float(np.percentile(values, 90))}
    n = len(rows)
    return {"count": n, "laps_distribution": dict(sorted(Counter(str(x["laps"]) for x in rows).items())), "finish_times_by_laps": grouped, "mean_pits": sum(len(x["pits"]) for x in rows)/n, "deficit_probability": sum(x["deficit_mj"] > 0 for x in rows)/n, "mean_energy_saved_mj": sum(x["energy_saved_mj"] for x in rows)/n, "mean_refuel_time_saved_s": sum(sum(p.get("refuel_time_saved_s", 0) for p in x["pits"]) for x in rows)/n}

def save_run(session: Session, kind: str, request: BaseModel, summary: dict) -> str:
    """Store request and summary atomically; never report a failed write as saved."""
    run_id = str(uuid4())
    session.add(Run(id=run_id, kind=kind, model_version=MODEL_VERSION, seed=request.config.seed, request_json=request.model_dump(mode="json"), summary_json=summary))
    try:
        session.commit()
    except SQLAlchemyError as exc:
        session.rollback()
        raise HTTPException(status_code=503, detail="Unable to save simulation") from exc
    return run_id

@app.get("/health")
def health() -> dict:
    return {"status": "ok"}

@app.post("/api/v1/simulate")
def simulate_endpoint(request: SimulateRequest, session: Session = Depends(get_session)) -> dict:
    data = simulate(request.config, request.strategy)
    summary = summarize(data["results"])
    run_id = save_run(session, "simulate", request, summary)
    return {"run_id": run_id, "model_version": MODEL_VERSION, "seed": request.config.seed, "summary": summary, "distribution": data["results"], "warnings": [WARNING]}

@app.post("/api/v1/compare")
def compare_endpoint(request: CompareRequest, session: Session = Depends(get_session)) -> dict:
    data = compare(request.config, request.strategy_a, request.strategy_b)
    pairs = [(a, b) for a, b in zip(data["a"], data["b"]) if a["laps"] == b["laps"]]
    deltas = [a["finish_s"] - b["finish_s"] for a, b in pairs]
    summary = {"comparison": data["summary"], "a": summarize(data["a"]), "b": summarize(data["b"]), "same_lap_delta_s": deltas, "same_lap_count": len(deltas), "lap_deltas": [a["laps"]-b["laps"] for a,b in zip(data["a"], data["b"])]}
    run_id = save_run(session, "compare", request, summary)
    return {"run_id": run_id, "model_version": MODEL_VERSION, "seed": request.config.seed, "summary": summary, "a": data["a"], "b": data["b"], "representative": data["representative"], "warnings": [WARNING]}

@app.get("/api/v1/history")
def history(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=1000000), session: Session = Depends(get_session)) -> dict:
    try:
        rows = session.scalars(select(Run).order_by(Run.created_at.desc(), Run.id.desc()).offset(offset).limit(limit)).all()
        return {"items": [{"id": r.id, "created_at": r.created_at.isoformat(), "kind": r.kind, "model_version": r.model_version, "seed": r.seed, "request": r.request_json, "summary": r.summary_json} for r in rows], "limit": limit, "offset": offset}
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Unable to read history") from exc
