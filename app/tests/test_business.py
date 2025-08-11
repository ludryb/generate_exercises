import pytest
from sqlmodel import SQLModel, Session, create_engine, select

from service.business import UserManager, Client, Admin
from models.models import Transaction



@pytest.fixture(scope="function")
def session():
    engine = create_engine("sqlite:///:memory:", echo=False)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        yield s

@pytest.fixture
def stub_exercise_generator(monkeypatch):
    def _create_ex(client):
        monkeypatch.setattr(
            client.exercise_generator, 
            "generate_exercises", 
            lambda _text: [("ex1", {}), ("ex2", {}), ("ex3", {}), ("ex4", {})])
    return _create_ex
        

@pytest.fixture
def demo_users(session):
    nmg = UserManager()
    client = nmg.register("Client", 
                          "client@example.com", 
                          "password1234", 
                          '+99647020202',
                          "client", 
                          session)
    admin = nmg.register("Admin", 
                         "admin@example.com", 
                         "password1234", 
                         "+79999989995",
                         "admin",
                         session)
    return client, admin


def test_register_users(session):
    nmg = UserManager()
    client = nmg.register("Test", 
                          "test@example.com", 
                          "password123", 
                          '+99647020204',
                          "client", 
                          session)
    admin = nmg.register("Super", 
                         "super@example.com", 
                         "password123", 
                         "+79999999999",
                         "admin", 
                         session)

    assert isinstance(client, Client)
    assert isinstance(admin, Admin)
    assert session.exec(
        select(Transaction).where(Transaction.user_id == client.user.id)
    ).first() is not None


def test_balance_operations(session, demo_users):
    client, _ = demo_users
    balance_before = client.view_balance(session)
    assert balance_before == 10
    client.add_credits(20, session)
    balance_after = client.view_balance(session)
    assert balance_after == 30


def test_exercise_generation(session, demo_users, stub_exercise_generator):
    client, _ = demo_users
    stub_exercise_generator(client)
    client.get_exercises("fake text for test", session, task_id="1")
    balance = client.view_balance(session)
    assert balance == 0


def test_transaction_history(session, demo_users):
    client, admin = demo_users
    client.add_credits(15, session)
    admin.admin_deposit(client.user.id, 25, session)
    transactions = admin.view_client_transactions(client.user.id, session)
    assert len(transactions) >= 3 


def test_prediction_history_with_cost(session, demo_users, stub_exercise_generator):
    client, _ = demo_users
    stub_exercise_generator(client)
    client.get_exercises("fake text for test", session, task_id="1")
    history = client.view_exercise_history_with_cost(session)
    assert len(history) > 0
    assert history[0]["cost"] == 10

def test_exercise_generation_deducts_only_on_success(session, demo_users, stub_exercise_generator):
    client, _ = demo_users
    start = client.view_balance(session)
    cost = client.cost_per_request
    stub_exercise_generator(client)
    client.get_exercises("fake text for test", session, task_id="1")
    assert client.view_balance(session) == start - cost


def test_register_duplicate_email(session):
    m = UserManager()
    m.register("U1", "dup@example.com", "pwd", "+998898837", "client", session)
    with pytest.raises(Exception):
        m.register("U2", "dup@example.com", "pwd2", "+998898837","client", session)
