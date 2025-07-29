"""
Здесь осуществляется связь между ORM и базой данных
"""

from sqlmodel import SQLModel, create_engine, Session, select
from contextlib import contextmanager
from .config import get_settings


engine = None

def get_engine():
    global engine
    assert DB_PORT is not None, "DB_PORT is None — проверь .env"
    if not engine:
        engine = create_engine(
            url=get_settings().db_url, echo=True,
            pool_size=5, max_overflow=10
        )
    return engine

def get_session():
    with Session(get_engine()) as session:
        yield session

def create_db_and_tables():
    SQLModel.metadata.create_all(get_engine())
    print("Tables created")

def drop_db_and_tables():
    SQLModel.metadata.drop_all(get_engine())
    print("Tables dropped")

def populate_demo_data():
    from models.models import BaseUser
    with Session(get_engine()) as session:
        if not session.exec(select(BaseUser)).first():
            demo_user = BaseUser(
                name="demo",
                email="demo@example.com",
                password="demo123"
            )
            session.add(demo_user)
            session.commit()
            print("Demo user added")

def init_db():
    create_db_and_tables()
    populate_demo_data()
