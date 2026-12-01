from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app


def make_client():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    Session = sessionmaker(eng, expire_on_commit=False)

    def override():
        with Session() as s:
            yield s

    app.dependency_overrides[get_db] = override
    return TestClient(app)  # no lifespan context -> create_all on real engine skipped


def test_login_and_me():
    c = make_client()
    assert c.get("/auth/me").status_code == 401
    assert c.post("/auth/login", json={"password": "nope"}).status_code == 401
    tok = c.post("/auth/login", json={"password": "change-me"}).json()["access_token"]
    r = c.get("/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200


def test_production_refuses_placeholder_secrets():
    import pytest
    from app.config import Settings, assert_safe_for_production

    with pytest.raises(RuntimeError, match="APP_PASSWORD"):
        assert_safe_for_production(Settings(environment="production"))
    assert_safe_for_production(Settings(environment="production", app_password="a-strong-password-1", jwt_secret="x" * 40))
    assert_safe_for_production(Settings(environment="dev"))  # dev keeps defaults
