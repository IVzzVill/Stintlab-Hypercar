"""API integration tests with an isolated SQLite database."""
import pytest
pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.exc import OperationalError
from src.api.database import Base, get_session
from src.api.db_models import Run
from src.api.main import app
import src.api.main as api_main

@pytest.fixture
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(api_main, "engine", engine)
    factory = sessionmaker(bind=engine)
    def override():
        with factory() as session:
            yield session
    app.dependency_overrides[get_session] = override
    with TestClient(app) as c:
        yield c, factory
    app.dependency_overrides.clear()
    engine.dispose()

def payload():
    return {"config": {"duration_hours": 6, "n_simulations": 1, "seed": 17, "pit_sigma_s": 0, "traffic_mean_s": 0}, "strategy": {}}

def test_health_validation_and_persistence(client):
    c, factory = client
    assert c.get('/health').json() == {"status": "ok"}
    assert c.post('/api/v1/simulate', json={"config": {"duration_hours": 7}, "strategy": {}}).status_code == 422
    response = c.post('/api/v1/simulate', json=payload())
    assert response.status_code == 200
    run = response.json()
    assert run['summary']['count'] == 1 and run['seed'] == 17
    history = c.get('/api/v1/history?limit=1').json()
    assert history['items'][0]['id'] == run['run_id']
    assert history['items'][0]['request']['config']['seed'] == 17
    assert c.get('/api/v1/history?limit=101').status_code == 422
    assert c.get('/api/v1/history?offset=1').json()['items'] == []
    with factory() as session:
        assert len(session.scalars(select(Run)).all()) == 1

def test_compare_identical_and_store(client):
    c, _ = client
    request = {"config": payload()['config'], "strategy_a": {}, "strategy_b": {}}
    response = c.post('/api/v1/compare', json=request)
    assert response.status_code == 200
    summary = response.json()['summary']
    assert summary['comparison']['ties'] == 1
    assert summary['same_lap_delta_s'] == [0]
    assert c.get('/api/v1/history').json()['items'][0]['kind'] == 'compare'

def test_database_failure_returns_503(client):
    c, factory = client
    class BrokenSession:
        def add(self, value): pass
        def commit(self): raise OperationalError('insert', {}, Exception('failed'))
        def rollback(self): pass
    app.dependency_overrides[get_session] = lambda: BrokenSession()
    assert c.post('/api/v1/simulate', json=payload()).status_code == 503
    with factory() as session:
        assert session.scalars(select(Run)).all() == []


def test_api_spa_profile_persists(client):
    c,_=client
    response=c.post('/api/v1/simulate',json={'config':{'circuit_id':'spa_2025','n_simulations':1,'seed':17},'strategy':{}})
    assert response.status_code==200
    saved=c.get('/api/v1/history').json()['items'][0]['request']['config']
    assert saved['circuit_id']=='spa_2025' and saved['duration_hours']==6
    assert saved['stint_energy_limit_mj']==897 and saved['base_lap_s']==124.5
    assert c.post('/api/v1/simulate',json={'config':{'circuit_id':'not-a-track'},'strategy':{}}).status_code==422


def test_weather_and_wet_are_accepted_and_persisted(client):
    c, _ = client
    request = {"config": {"duration_hours": 6, "n_simulations": 1, "weather_enabled": True, "weather_initial": "rain", "pit_sigma_s": 0}, "strategy_a": {"tyre_compound": "wet"}, "strategy_b": {"tyre_compound": "wet"}}
    response = c.post("/api/v1/compare", json=request)
    assert response.status_code == 200
    assert response.json()["summary"]["comparison"]["ties"] == 1
    saved = c.get("/api/v1/history").json()["items"][0]["request"]
    assert saved["config"]["weather_initial"] == "rain"
    assert saved["strategy_a"]["tyre_compound"] == "wet"


def test_api_refuel_savings_in_summary_and_results(client):
    c, _ = client
    response = c.post('/api/v1/simulate', json=payload())
    assert response.status_code == 200
    body = response.json()
    expected = sum(p['refuel_time_saved_s'] for p in body['distribution'][0]['pits'])
    assert body['summary']['mean_refuel_time_saved_s'] == pytest.approx(expected)


def test_fuji_is_accepted_by_api_and_history(client):
    c, _ = client
    response = c.post('/api/v1/simulate', json={'config': {'circuit_id': 'fuji_2025', 'n_simulations': 1, 'seed': 7}, 'strategy': {}})
    assert response.status_code == 200
    saved = c.get('/api/v1/history').json()['items'][0]['request']['config']
    assert saved['circuit_id'] == 'fuji_2025' and saved['stint_energy_limit_mj'] == 893


@pytest.mark.parametrize("overrides", [
    {"base_lap_s": 0.001},
    {"traffic_interval_s": 0.001},
    {"sc_rate_per_hour": 10000},
    {"slow_zone_rate_per_hour": 10000},
    {"fcy_rate_per_hour": 10000},
    {"n_simulations": 2001},
])
def test_api_rejects_resource_exhaustion_inputs(client, overrides):
    c, _ = client
    request = payload()
    request["config"].update(overrides)
    assert c.post('/api/v1/simulate', json=request).status_code == 422


def test_history_rejects_extreme_offset(client):
    c, _ = client
    assert c.get('/api/v1/history?offset=1000001').status_code == 422
