# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from planogram.api.routes import db_dep
from planogram.main import create_app
from planogram.models import Product


@pytest.fixture(name="db")
def db_fixture():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(db):
    app = create_app()
    app.dependency_overrides[db_dep] = lambda: db
    return TestClient(app)


@pytest.fixture(name="product")
def product_fixture(db):
    p = Product(code="T001", upc="000000000001", brand="Late July", description="Crackers 8 oz",
                category="Snacks", width_mm=155, height_mm=210, depth_mm=60, weight_g=400,
                velocity=12, margin=0.3)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@pytest.fixture(name="shelf")
def shelf_fixture(client):
    fx = client.post("/api/v1/fixtures", json={"name": "A", "width_mm": 1200, "height_mm": 1800}).json()
    sh = client.post(f"/api/v1/fixtures/{fx['id']}/shelves",
                     json={"elevation_mm": 400, "depth_mm": 400}).json()
    return fx, sh
