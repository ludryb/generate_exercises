"""
Здесь содержится бизнес-логика, которая завязана на внешних зависимостях
Здесь мог бы содержатся метод get_exercises класса Client, будь он сложнее:
платные/бесплатные юзеры, бонуснные баллы, генерация на Celery
"""

from typing import Optional, Union, Sequence, Callable
from datetime import datetime
from sqlmodel import Session, select
import json

from service.security import hash_password, verify_password
from models.models import BaseUser, Transaction, Action, Exercise
from service.exercise_model import Model
from auth.jwt import create_access_token
from service.exercise_model import generate_4_exercises_from_selected_sentences
from service.nlp_pipeline import get_nlp_tokenize
from service.classification_model import SentencePredictionService

ClientFactory = Callable[[BaseUser], "Client"]

class ExerciseGenerator:
    """
    Генерация 4 упражнений из пула предложений (target + fallback)
    """
    def generate_exercises(self, 
                           text: str, 
                           selected_sentences: Sequence[str]
    ) -> list[tuple[str, dict]]:
        
        model = Model(text)
        exercises = generate_4_exercises_from_selected_sentences(
            model, 
            selected_sentences
        )
        return [
            ("exercises_1", exercises[0].__dict__),
            ("exercises_2", exercises[1].__dict__),
            ("exercises_3", exercises[2].__dict__),
            ("exercises_4", exercises[3].__dict__),
        ]


class Client:
    """	
    генерация упражнений, списание средств, логирование действий
    """
    def __init__(
            self, 
            user: BaseUser,
            *,
            sentence_selector: SentencePredictionService,
            exercise_generator: ExerciseGenerator | None = None,
            cost_per_request: int = 10,
        ) -> None:
        self.user = user
        self.sentence_selector = sentence_selector
        self.exercise_generator = exercise_generator or ExerciseGenerator()
        self.cost_per_request = cost_per_request

    def get_exercises(
            self,
            text: str,
            target_level: str,
            session: Session,
            task_id: str,
        ) -> list[Exercise]:

        price = self.cost_per_request
        current_balance = self.view_balance(session)

        if current_balance < price:
            raise ValueError('Недостаточно средств')
        
        nlp = get_nlp_tokenize()
        doc = nlp(text)
        sentences = [s.text.strip() for s in doc.sentences if s.text and s.text.strip()]
        selected = self.sentence_selector.select_sentences(sentences, target_level, limit=4)

        if not selected:
            raise ValueError("Не удалось подобрать предложения нужного уровня")
        generated = self.exercise_generator.generate_exercises(text, selected)
        transaction = Transaction(
            user_id=self.user.id,
            amount=price,
            type='withdrawal',
            time=datetime.now()
        )
        session.add(transaction)
        session.commit()
        session.refresh(transaction)
        exercises = []
        for task_type, content in generated:
            exercise = Exercise(
                user_id=self.user.id,
                task_type=task_type,
                content=json.dumps(content),
                created_at=datetime.now(),
                task_id=task_id
            )
            session.add(exercise)
            exercises.append(exercise)

            session.add(Action(
                user_id=self.user.id,
                transaction_id=transaction.id,
                action_type='exercise_created',
                role=self.user.role,
                input=json.dumps({
                    "text": text,
                    "target_level": target_level,
                    "selected_sentences": selected,
                }),
                output=json.dumps({
                    "task_type": task_type,
                    "content": content
                }),
                time=datetime.now()
            ))

        session.commit()
        return exercises
    
    def view_balance(self, session: Session) -> int:
        return Balance.check_balance(self.user.id, self.user.role, session)

    def add_credits(self, amount: int, session: Session) -> 'str | ValueError':
        return Balance.deposit(self.user.id, amount, self.user.role, session)
    
    def view_exercise_history(self, session: Session) -> list[Exercise]:
        ex = session.exec(
            select(Exercise).where(Exercise.user_id == self.user.id)
        ).all()
        return ex

    def view_exercise_history_with_cost(self, session: Session) -> list[dict]:
        actions = session.exec(
            select(Action)
            .where(Action.user_id == self.user.id, 
                   Action.action_type == 'exercise_created')
            .order_by(Action.time)
        ).all()

        if not actions:
            raise ValueError("История предсказаний отсутствует")

        result = []
        for action in actions:
            txn = None
            if action.transaction_id:
                txn = session.get(Transaction, action.transaction_id)

            result.append({
                "time": action.time.isoformat(),
                "input": action.input,
                "output": action.output,
                "cost": txn.amount if txn else None
            })

        return result
    
     

class Admin:
    """
    определение паспорта администратора и роли
    у администратора есть история действий 
    """
    def __init__(self, user: BaseUser) -> None:
        self.user = user
    
    def admin_deposit(self, user_id: int, 
                      amount: int, session: Session) -> 'str | ValueError':
        session.add(Action(
            user_id=self.user.id,
            action_type='admin_deposit',
            role=self.user.role,
            input=json.dumps({"target_user": user_id, "amount": amount}),
            time=datetime.now()
        ))
        session.commit()
        return Balance.deposit(user_id, amount, self.user.role, session)


    def view_client_transactions(self, 
                                 user_id: int, 
                                 session: Session) -> list[Transaction]:
        transactions = session.exec(
            select(Transaction).where(Transaction.user_id == user_id)
        ).all()
        
        if not transactions:
            raise ValueError(f"У пользователя {user_id} нет транзакций")

        action = Action(
            user_id=self.user.id,
            action_type='view_client_transactions',
            role=self.user.role,
            input=json.dumps([user_id]),
            time=datetime.now()
        )
        session.add(action)
        session.commit()
        return transactions


class UserManager:
    """
    управление регистрацией, сохранение и загрузкой, входом пользователей
    """
    def __init__(self, client_factory: ClientFactory) -> None:
        self.client_factory = client_factory

    def _find_user_by_email(self, email: str, session: Session) -> Optional[BaseUser]:
        user = session.exec(select(BaseUser).where(BaseUser.email == email)).first()
        return user
    
    def register(self, 
                 name: str, 
                 email: str, 
                 password: str, 
                 phone_number: str,
                 role: str, 
                 session: Session) -> Union[Client, Admin]:
        if self._find_user_by_email(email, session):
            raise ValueError(f"Пользователь с email {email} уже существует")
        
        if role not in ("client", "admin"):
            raise ValueError("Недопустимая роль")

        user = BaseUser(name=name, 
                        email=email, 
                        password=hash_password(password), 
                        phone_number=phone_number,
                        role=role, 
                        )
        session.add(user)
        session.commit()
        session.refresh(user)

        if role == "client":
            tn = Transaction(
                user_id=user.id,
                amount=10,
                type='deposit',
                time=datetime.now()
            )
            session.add(tn)

        action = Action(
            user_id=user.id,
            action_type="register_admin" if role == "admin" else "register",
            role=role,
            input=json.dumps([name, email]),
            output=json.dumps({"status": "registered"}),
            time=datetime.now(),
        )
        session.add(action)
        session.commit()
    
        return Admin(user) if role == "admin" else self.client_factory(user)
        

    def login(self, email: str, password: str, session: Session) -> dict:
        user = self._find_user_by_email(email, session)
        if not user:
            raise ValueError('Неверный email')
        if not verify_password(password, user.password or ''):
            raise ValueError('Неверный пароль')

        token = create_access_token({'sub': user.id})

        action = Action(
            user_id=user.id,
            action_type='login',
            role=user.role,
            input=json.dumps([email]),
            output=json.dumps({"status": "login_success"}),
            time=datetime.now(),
        )
        session.add(action)
        session.commit()
        return {
            "access_token": token,
            "token_type": 'bearer',
            "user": user
        }
    
    def login_by_phone(self, phone_number: str, session: Session) -> dict:
        user = session.exec(select(BaseUser).where(BaseUser.phone_number == phone_number)).first()
        if not user:
            raise ValueError("Пользователь с таким номером не найден")

        token = create_access_token({'sub': user.id})

        action = Action(
            user_id=user.id,
            action_type='login_by_phone',
            role=user.role,
            input=json.dumps([phone_number]),
            output=json.dumps({"status": "login_success"}),
            time=datetime.now(),
        )
        session.add(action)
        session.commit()

        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user
        }


class Balance:
    """
    списание, пополнение, проверка баланса
    """
    @staticmethod
    def check_balance(user_id: int, role: str, session: Session) -> int:
        if role != "client":
            return 0
        tn = session.exec(
            select(Transaction).where(Transaction.user_id == user_id)
        ).all()
        action = Action(
            user_id=user_id,
            action_type='get_balance',
            role=role,
            input=json.dumps([user_id]),
            time=datetime.now(),
        )
        session.add(action)
        session.commit()
        return sum(
            [t.amount if t.type == 'deposit' else -t.amount for t in tn]
        )

    @staticmethod
    def deposit(user_id: int, amount: int, 
                role: str, session: Session) -> 'str | ValueError':

        if amount <= 0:
            raise ValueError("Сумма должна быть положительной")
        
        user = session.exec(
            select(BaseUser).where(BaseUser.id == user_id, 
                                   BaseUser.role == 'client')
        ).first()
        
        if not user:
            raise ValueError(f"Пользователь {user_id} не найден")
        
        tn = Transaction(
            user_id=user_id,
            amount=amount,
            type='deposit',
            time=datetime.now()
        )
        session.add(tn)
        session.commit()
        session.refresh(tn)

        action = Action(
            user_id=user_id,
            transaction_id=tn.id,
            action_type='deposit',
            role=role,
            input=json.dumps([user_id, amount]),
            time=datetime.now(),
        )
        session.add(action)
        session.commit()
        return 'Баланс успешно пополнен'    
