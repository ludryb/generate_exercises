"""
Здесь осуществляется связь между ORM и базой данных
"""
from sqlalchemy import inspect
from sqlmodel import SQLModel, create_engine, Session, select
from typing import Optional

from database.config import get_settings
from models.models import BaseUser

from service.business import UserManager, Client, Admin
from service.classification_model import SentencePredictionService
from service.providers import get_sentence_selector, make_client_factory


engine = None

def get_engine():
    global engine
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
        try:
            if not session.exec(select(BaseUser)).first():
                demo_user = BaseUser(
                    name="demo",
                    email="demo@example.com",
                    password="demo123",
                    role="client"
                )
                session.add(demo_user)
                session.commit()
                print("Demo user added")
        except Exception as e:
            print(f"Ошибка при добавлении демо-пользователя: {e}")


def _tables_exist() -> bool:
    inspector = inspect(get_engine())
    return bool(inspector.get_table_names())

def _get_user_by_email(session: Session, email: str) -> Optional[BaseUser]:
    return session.exec(select(BaseUser).where(BaseUser.email == email)).first()


def _get_user_by_role(session: Session, role: str) -> Optional[BaseUser]:
    return session.exec(select(BaseUser).where(BaseUser.role == role)).first()


def init_db(*, run_smoke: bool = True) -> str:
    if _tables_exist():
        return "INFO: Tables already exist. Skipping initialization"

    # 1) создаём таблицы
    create_db_and_tables()
    print("+++New tables created")

    # 2) создаём зависимости
    client_factory = make_client_factory()

    # 3) создаём демо-пользователей идемпотентно
    with Session(get_engine()) as session:
        mng = UserManager(client_factory=client_factory)

        # --- CLIENT ---
        try:
            client = mng.register(
                "Bubu",
                "bubu@love.you",
                "test123",
                "+19017051131",
                "client",
                session,
            )
            print("+++Client created")
        except Exception as e:
            print(f"Client register error: {e}")
            existing = _get_user_by_email(session, "bubu@love.you") or _get_user_by_role(session, "client")
            if existing is None:
                raise
            client = client_factory(existing)
            print("+++Client loaded from DB")

        # --- ADMIN ---
        try:
            admin = mng.register(
                "Dudu",
                "dudu@love.you",
                "test123",
                "+29017051131",
                "admin",
                session,
            )
            print("+++Admin created")
        except Exception as e:
            print(f"Admin register error: {e}")
            existing = _get_user_by_email(session, "dudu@love.you") or _get_user_by_role(session, "admin")
            if existing is None:
                raise
            admin = Admin(existing)
            print("+++Admin loaded from DB")

        # 4) тест баланса/пополнения (по твоей логике баланс считают транзакции)
        try:
            client.add_credits(42, session)
            print("+++Client credits added")
            print("+++Client balance:", client.view_balance(session))
        except Exception as e:
            print(f"Balance/credit error: {e}")

        # 5) smoke: генерация упражнений (новая сигнатура)
        if run_smoke:
            try:
                task_id = str(uuid.uuid4())
                exercises = client.get_exercises(
                    text=(
                        """
                        Once upon a time there was a sweet little girl. Everyone who saw 
                        her liked her, but most of all her grandmother, who did not know 
                        what to give the child next. Once she gave her a little cap made 
                        of red velvet. Because it suited her so well, and she wanted to 
                        wear it all the time, she came to be known as Little Red Cap.
                        One day her mother said to her, "Come Little Red Cap. Here is 
                        a piece of cake and a bottle of wine. Take them to your grandmother. 
                        She is sick and weak, and they will do her well. Mind your manners 
                        and give her my greetings. Behave yourself on the way, and do not 
                        leave the path, or you might fall down and break the glass, and 
                        then there will be nothing for your sick grandmother.Do you think 
                                                        you can do that?"""
                    ),
                    target_level="A2",
                    session=session,
                    task_id=task_id,
                )
                print(f"+++Exercises generated: {len(exercises)}")
                print("+++Balance now:", client.view_balance(session))
            except Exception as e:
                print(f"Exercise generation error: {e}")

        # 6) smoke: админ-депозит и просмотры
        try:
            admin.admin_deposit(client.user.id, 33, session)
            print("+++Admin added deposit to client")
        except Exception as e:
            print(f"Admin deposit error: {e}")

        try:
            txns = admin.view_client_transactions(client.user.id, session)
            print(f"+++Admin checked client transactions: {len(txns)}")
        except Exception as e:
            print(f"View transactions error: {e}")

        try:
            hist = client.view_exercise_history(session)
            print(f"+++Client checked exercise history: {len(hist)}")
        except Exception as e:
            print(f"Exercise history error: {e}")

        # если хочешь — полезнее это, потому что возвращает cost:
        try:
            hist_cost = client.view_exercise_history_with_cost(session)
            print(f"+++Client history with cost: {len(hist_cost)}")
        except Exception as e:
            print(f"Exercise history with cost error: {e}")

    return "OK: DB initialized"
    
# def init_db():

#     engine = get_engine()
#     inspector = inspect(engine)

#     existing_tables = inspector.get_table_names()
#     if existing_tables:
#         return "INFO: Tables already exist. Skipping initialization"

#     from models.models import BaseUser
#     from service.business import Client, UserManager, Admin

#     create_db_and_tables()
#     print('+++New tables created')


#     populate_demo_data()
#     print('+++Demo user added without hashed password')

#     with Session(get_engine()) as session:

#         mng = UserManager(client_factory=client_factory)
#         try: 
#             client = mng.register("Bubu", "bubu@love.you", 
#                                 "test123", "+19017051131", "client", session)
#             print("+++Client created")    
#         except Exception as e:
#             client = Client(session.exec(select(BaseUser).where(BaseUser.role == "client")).first())
#             print(f"Error: {e}")
#             print("============Does not create client============")
#             print(f"Client already exists: {client}")

#         try:
#             admin = mng.register("Dudu", "dudu@love.you", 
#                                 "test123", "+29017051131", "admin", session)
#             print("+++Admin created")
#         except Exception as e:
#             admin = Admin(session.exec(select(BaseUser).where(BaseUser.role == "admin")).first())
#             print(f"Error: {e}")
#         print("============Does not create admin============")

#         try:
#             client.add_credits(42, session)
#             print("+++Client credits added")
#         except Exception as e:
#             print(f"Error: {e}")
#             print("============Does not add credits============")
            

#         try:
#             client.view_balance(session)
#             print("+++Client balance checked")
#         except Exception as e:
#             print(f"Error: {e}")
#             print("============Does not check balance============")
        
        
#         try:
#             import uuid
#             task_id = str(uuid.uuid4())
#             exercises = client.get_exercises("""
#             Once upon a time there was a sweet little girl. Everyone who saw 
#             her liked her, but most of all her grandmother, who did not know 
#             what to give the child next. Once she gave her a little cap made 
#             of red velvet. Because it suited her so well, and she wanted to 
#             wear it all the time, she came to be known as Little Red Cap.
#             One day her mother said to her, "Come Little Red Cap. Here is 
#             a piece of cake and a bottle of wine. Take them to your grandmother. 
#             She is sick and weak, and they will do her well. Mind your manners 
#             and give her my greetings. Behave yourself on the way, and do not 
#             leave the path, or you might fall down and break the glass, and 
#             then there will be nothing for your sick grandmother.Do you think 
#                                             you can do that?""", session, task_id=task_id)
#             print(f"+++Exercises generated: {len(exercises)}, balance now:", client.view_balance(session))
#         except Exception as e:
#             print(f"Error: {e}")
#             print("============Does not generate exercises============")
        
#         try:
#             admin.admin_deposit(client.user.id, 33, session)
#             print("+++Admin added deposit to client")
#         except Exception as e:
#             print(f"Error: {e}")
#             print("============Does not add deposit to client============")
        
#         try:
#             admin.view_client_transactions(client.user.id, session)
#             print("+++Admin checked client transactions")
#         except Exception as e:
#             print(f"Error: {e}")
#             print("============Admin does not check client transactions============")

#         try:
#             client.view_exercise_history(session)
#             print("+++Client checked exercise history")
#         except Exception as e:
#             print(f"Error: {e}")
#             print("============Does not check exercise history============")