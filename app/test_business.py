# tests/test_business.py
import pytest
from sqlmodel import SQLModel, Session, create_engine

from service.business import UserManager, Balance, Client, Admin
from models.models import BaseUser, Transaction, Action
from database.config import get_settings


@pytest.fixture(name="session")
def session_fixture():
    engine = create_engine(get_settings().db_url)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture
def demo_users(session):
    manager = UserManager()
    client = manager.register("Client", "client@example.com", "password", "client", session)
    admin = manager.register("Admin", "admin@example.com", "password", "admin", session)
    return client, admin


def test_register_users(session):
    manager = UserManager()
    client = manager.register("Test", "test@example.com", "123", "client", session)
    admin = manager.register("Super", "super@example.com", "456", "admin", session)

    assert isinstance(client, Client)
    assert isinstance(admin, Admin)
    assert session.exec(
        Transaction.select().where(Transaction.user_id == client.user.id)
    ).first() is not None


def test_balance_operations(session, demo_users):
    client, _ = demo_users
    balance_before = client.view_balance(session)
    assert balance_before == 10

    client.add_credits(20, session)
    balance_after = client.view_balance(session)
    assert balance_after == 30


def test_exercise_generation(session, demo_users):
    client, _ = demo_users
    exercises = client.get_exercises("The quick brown fox", session)
    assert len(exercises) == 4

    balance = client.view_balance(session)
    assert balance == 20  # было 30, генерация стоила 10


def test_transaction_history(session, demo_users):
    client, admin = demo_users
    client.add_credits(15, session)
    admin.admin_deposit(client.user.id, 25, session)

    transactions = admin.view_client_transactions(client.user.id, session)
    assert len(transactions) >= 3  # initial + client deposit + admin deposit


def test_prediction_history_with_cost(session, demo_users):
    client, _ = demo_users
    client.get_exercises("A test sentence.", session)

    history = client.view_exercise_history_with_cost(session)
    assert len(history) > 0
    assert history[0]["cost"] == 10
