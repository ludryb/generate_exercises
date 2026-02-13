# API tests 
import json
import pytest

from datetime import datetime
from fastapi import FastAPI
from fastapi.testclient import TestClient
from routes import auth as auth_routes
from routes import user as user_routes
from routes import admin as admin_routes
from routes import exercises as exercises_routes
from sqlmodel import SQLModel, Session, create_engine, select
from sqlalchemy.pool import StaticPool
from types import SimpleNamespace

from database.database import get_session as dep_get_session
from models.models import Transaction, Exercise, Exercise, BaseUser
from service.business import UserManager, Admin, Client




# без :memory:, иначе не шарится
@pytest.fixture(scope="session")
def engine():
    engine = create_engine(
        "sqlite://",  
        echo=False,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    yield engine
    
@pytest.fixture
def db_session(engine):
    with Session(engine) as s:
        yield s

@pytest.fixture
def session_override(engine):
    def _override_session():
        with Session(engine) as s:
            yield s
    return _override_session

@pytest.fixture
def api_app(session_override):
    app = FastAPI()
    app.include_router(auth_routes.router)
    app.include_router(user_routes.router)
    app.include_router(admin_routes.router)
    app.include_router(exercises_routes.router)
    app.dependency_overrides[dep_get_session] = session_override
    return app

@pytest.fixture
def api_client(api_app):
    return TestClient(api_app)

@pytest.fixture
def api_users(db_session):
    client = db_session.exec(
            select(BaseUser).where(BaseUser.email == "client@example.com")
        ).first()
    admin = db_session.exec(
            select(BaseUser).where(BaseUser.email == "admin@example.com")
        ).first()
    
    if client is not None and admin is not None:
            return Client(client), Admin(admin)
    
    mng = UserManager()
    client = mng.register("Client", 
                          "client@example.com", 
                          "password1234", 
                          '+99647020202',
                          "client", 
                          db_session)
    admin = mng.register("Admin", 
                         "admin@example.com", 
                         "password1234", 
                         "+79999989995",
                         "admin",
                         db_session)
    return client, admin

# AUTH
def test_auth_registration_redirect(monkeypatch, api_client):
    monkeypatch.setattr(
        UserManager, "register", lambda *args, **kwargs: None
    )
    resp = api_client.post(
        "/auth/registration",
        data=dict(
            name="John", email="john@example.com", password="pwd",
            phone_number="+7999", role="client"
        ),
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert resp.headers["location"] == "/"


def test_auth_logging_sets_cookie_and_redirects_client(monkeypatch, api_client):
    fake_user = SimpleNamespace(role="client")
    def _fake_login(self, email, password, session):
        return {"user": fake_user, "access_token": "token123"}

    monkeypatch.setattr(UserManager, "login", _fake_login)

    resp = api_client.post(
        "/auth/logging",
        data=dict(email="john@example.com", password="pwd"),
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/dashboard"
    cookies = resp.headers.get("set-cookie", "")
    assert "access_token=" in cookies


# USER
def test_users_balance_authorized(api_app, api_client, api_users):
    client_user, _ = api_users
    api_app.dependency_overrides[user_routes.get_current_user] = lambda: client_user.user

    resp = api_client.get("/users/balance")
    assert resp.status_code == 200
    assert resp.json() == 10


def test_users_add_credits_positive(api_app, api_client, api_users):
    client_user, _ = api_users
    api_app.dependency_overrides[user_routes.get_current_user] = lambda: client_user.user

    resp = api_client.post("/users/credits", data={"amount": 15})
    assert resp.status_code == 200
    assert resp.json() == "Баланс успешно пополнен"

    resp2 = api_client.get("/users/balance")
    assert resp2.status_code == 200
    assert resp2.json() == 25  


def test_users_exercises_history_parses_json(api_app, api_client, api_users):
    client_user, _ = api_users
    class FakeClient:
        def view_exercise_history(self, session):
            ex = Exercise(content=json.dumps({"a": 1}))
            return [ex]

    api_app.dependency_overrides[user_routes.get_current_user] = lambda: client_user.user
    api_app.dependency_overrides[user_routes.get_client] = lambda: FakeClient()

    resp = api_client.get("/users/exercises-history")
    assert resp.status_code == 200
    assert resp.json() == [{"a": 1}]


def test_users_exercises_history_with_cost_parses_and_augments(api_app, api_client, api_users):
    client_user, _ = api_users

    now = datetime.now()
    raw_item = {
        "output": json.dumps({"ok": True}),
        "cost": 10,
        "time": now.isoformat(),
        "input": "some input text",
    }

    class FakeClient:
        def view_exercise_history_with_cost(self, session):
            return [raw_item]

    api_app.dependency_overrides[user_routes.get_current_user] = lambda: client_user.user
    api_app.dependency_overrides[user_routes.get_client] = lambda: FakeClient()

    resp = api_client.get("/users/exercises-history-with-cost")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list) and len(data) == 1
    assert data[0]["ok"] is True
    assert data[0]["cost"] == 10
    assert "time" in data[0]
    assert "input" in data[0]


def test_get_current_user_invalid_token_returns_401(api_app, api_client):
    # Override token dependency to return a non-integer subject
    from auth.auth import authenticate_combined as dep_authenticate_combined
    api_app.dependency_overrides[dep_authenticate_combined] = lambda: {"sub": "abc"}

    resp = api_client.get("/users/balance")
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid token"


def test_get_current_user_missing_user_returns_401(api_app, api_client):
    # Provide a valid integer user id that does not exist in DB
    from auth.auth import authenticate_combined as dep_authenticate_combined
    api_app.dependency_overrides[dep_authenticate_combined] = lambda: {"sub": 999999}

    resp = api_client.get("/users/balance")
    assert resp.status_code == 401
    assert resp.json()["detail"] == "User not found"


def test_users_exercises_history_returns_empty_on_client_error(api_app, api_client, api_users):
    # If the underlying client raises, the endpoint should return an empty list
    client_user, _ = api_users

    class ErrClient:
        def view_exercise_history(self, session):
            raise RuntimeError("boom")

    from routes import user as user_routes
    api_app.dependency_overrides[user_routes.get_current_user] = lambda: client_user.user
    api_app.dependency_overrides[user_routes.get_client] = lambda: ErrClient()

    resp = api_client.get("/users/exercises-history")
    assert resp.status_code == 200
    assert resp.json() == []


def test_users_exercises_history_skips_empty_and_invalid_json(api_app, api_client, api_users):
    # Items with empty content or invalid JSON should be skipped
    client_user, _ = api_users

    bad_empty = Exercise(content="")
    bad_json = Exercise(content="{not-json}")
    good = Exercise(content=json.dumps({"ok": 1}))

    class FakeClient:
        def view_exercise_history(self, session):
            return [bad_empty, bad_json, good]

    from routes import user as user_routes
    api_app.dependency_overrides[user_routes.get_current_user] = lambda: client_user.user
    api_app.dependency_overrides[user_routes.get_client] = lambda: FakeClient()

    resp = api_client.get("/users/exercises-history")
    assert resp.status_code == 200
    assert resp.json() == [{"ok": 1}]


def test_users_exercises_history_with_cost_clears_on_malformed_output(api_app, api_client, api_users):
    # If any item has malformed JSON in output, the route resets the list to []
    client_user, _ = api_users

    raw_bad = {
        "output": "{bad-json}",
        "cost": 10,
        "time": datetime.now().isoformat(),
        "input": "x" * 150,
    }

    class FakeClient:
        def view_exercise_history_with_cost(self, session):
            return [raw_bad]

    from routes import user as user_routes
    api_app.dependency_overrides[user_routes.get_current_user] = lambda: client_user.user
    api_app.dependency_overrides[user_routes.get_client] = lambda: FakeClient()

    resp = api_client.get("/users/exercises-history-with-cost")
    assert resp.status_code == 200
    assert resp.json() == []


# ADMIN
def test_admin_deposit_redirect(api_app, api_client, api_users, monkeypatch):
    client_user, admin_user = api_users
    api_app.dependency_overrides[admin_routes.get_admin] = lambda: Admin(user=admin_user.user)
    monkeypatch.setattr(Admin, "admin_deposit", lambda *args, **kwargs: None)

    resp = api_client.post(
        "/users/user/deposit",
        data={"client_id": client_user.user.id, "amount": 33},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert resp.headers["location"] == "/admin_dashboard"


def test_admin_transactions_returns_list(api_app, api_client, api_users, monkeypatch):
    client_user, admin_user = api_users

    api_app.dependency_overrides[admin_routes.get_admin] = lambda: Admin(user=admin_user.user)

    fake_txs = [Transaction(user_id=client_user.user.id, amount=10, type="deposit")]
    monkeypatch.setattr(Admin, "view_client_transactions", lambda self, uid, s: fake_txs)

    resp = api_client.get(f"/users/user/transactions?client_id={client_user.user.id}")
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list) and len(body) == 1
    assert body[0]["user_id"] == client_user.user.id
    assert body[0]["amount"] == 10

# EXERCISE
async def _fake_connect_robust(*args, **kwargs):
    class FakeChannel:
        def __init__(self):
            self.default_exchange = self
        async def declare_queue(self, *a, **k):
            return None
        async def publish(self, *a, **k):
            return None
    class FakeConn:
        async def channel(self):
            return FakeChannel()
    return FakeConn()


def test_enqueue_exercise_accepts_txt_and_queues(monkeypatch, api_app, api_client, api_users):
    client_user, _ = api_users
    api_app.dependency_overrides[user_routes.get_current_user] = lambda: client_user.user
    monkeypatch.setattr(exercises_routes, "connect_robust", _fake_connect_robust)

    files = {"file": ("sample.txt", b"hello world", "text/plain")}
    resp = api_client.post("/exercises", files=files, follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"].startswith("/tasks/")


def test_enqueue_exercise_rejects_non_txt(api_app, api_client, api_users):
    client_user, _ = api_users
    api_app.dependency_overrides[user_routes.get_current_user] = lambda: client_user.user

    files = {"file": ("image.png", b"...", "image/png")}
    resp = api_client.post("/exercises", files=files)
    assert resp.status_code == 400
