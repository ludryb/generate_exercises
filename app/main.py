import json, random, re, hashlib
from datetime import datetime

USER_ID_COUNTER = 0
USER_FILENAME = 'users.json'


class BaseUser:
    """	
    паспорт базового юзера
    """
    def __init__(self, name: str, email: str, password: str, 
                 hash_pass: bool = True) -> None:
        if not name or not re.match(r"^[A-Za-z0-9\s\-]+$", name):
            raise ValueError('Некорректное имя: только латиница, пробелы и тире')
        if not re.match(r"^[\w\.-]+@[\w\.-]+\.\w+$", email):
            raise ValueError('Некорректный email')
        if not re.match(r"^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d]{6,}$", password):
            raise ValueError('Пароль должен быть не менее 6 символов, с хотя бы одной буквой и цифрой')
        global USER_ID_COUNTER
        self.id = USER_ID_COUNTER
        USER_ID_COUNTER += 1
        self.name = name
        self.email = email
        self.password = (hashlib.sha256(password.encode()).hexdigest() 
                         if hash_pass else password)
        
    def check_password(self, password: str) -> bool:
        return self.password == hashlib.sha256(password.encode()).hexdigest()
    
    @classmethod
    def load_from_json(cls, data: dict):
        obj = cls.__new__(cls)
        obj.id = data['id']
        obj.name = data['name']
        obj.email = data['email']
        obj.password = data['password']
        return obj

class Client(BaseUser):
    """	
    определение паспорта клиента и его роли
    у клиента есть баланс, история транзакций, генерация упражнений, 
    история упражнений, история действий
    единственное действие - генерация упражнений
    """
    def __init__(self, name: str, email: str, password: str) -> None:
        super().__init__(name, email, password)
        self.balance = Balance()
        self.transactions_history = TransactionHistory()
        self.exercises = ExerciseGenerator()
        self.exercises_history = ExerciseHistory()
        self.actions = ActionsHistory()

    def get_role(self) -> str:
        return 'client'
    
    @classmethod
    def load_from_json(cls, data: dict) -> 'Client':
        obj = cls.__new__(cls)
        obj.id = data['id']
        obj.name = data['name']
        obj.email = data['email']
        obj.password = data['password']
        obj.balance = Balance(data['balance'])

        obj.transactions_history = TransactionHistory()
        for tr in data.get('balance_history', []):
            obj.transactions_history.log_transaction(Transaction(
                user_id=tr['user_id'],
                amount=tr['amount'],
                type=tr['type']
            ))

        obj.exercises = ExerciseGenerator()

        obj.exercises_history = ExerciseHistory()
        for ex in data.get('exercises_history', []):
            obj.exercises_history.log_generated_exercise(Exercise(
                task_type=ex['task_type'],
                content=ex['content'],
                timestamp=ex['timestamp']
            ))

        obj.actions = ActionsHistory()
        for act in data.get('actions', []):
            obj.actions.log_action(act)

        return obj
    
    def get_exercises(self, sentences: str) -> list['Exercise']:
        price = 10 
        tn = Transaction(self.id, price, 'withdrawal')
        self.balance.withdraw(price)
        self.transactions_history.log_transaction(tn)
        user_exercises = self.exercises.generate_exercises(sentences)
        for ex in user_exercises:
            self.exercises_history.log_generated_exercise(ex)

        self.actions.log_action(Action(
            user_id=self.id,
            action_type='get_exercises',
            role=self.get_role(),
            input=sentences,
            output=user_exercises,
            balance=self.balance.amount,
            time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        ))
        return user_exercises
     

class Admin(BaseUser):
    """
    определение паспорта администратора и роли
    у администратора есть история действий 
    """
    def __init__(self, name: str, email: str, password: str) -> None:
        super().__init__(name, email, password)
        self.actions = ActionsHistory()

    def get_role(self) -> str:
        return 'admin'
    
    @classmethod
    def load_from_json(cls, data: dict) -> 'Admin':
        obj = cls.__new__(cls)
        obj.id = data['id']
        obj.name = data['name']
        obj.email = data['email']
        obj.password = data['password']
        obj.actions = ActionsHistory()
        for act in data.get('actions', []):
            obj.actions.log_action(act)
        return obj
    
    def change_client_balance(self, 
                              user_id: int, 
                              amount: int, 
                              users: list['BaseUser']) -> 'str | ValueError':
        if amount <= 0:
            raise ValueError("Сумма должна быть положительной")
        for user in users:
            if isinstance(user, Client) and user.id == user_id:
                user.balance.deposit(amount)
                self.actions.log_action(Action(
                    user_id=self.id,
                    action_type='change_balance',
                    role=self.get_role(),
                    input=[user_id, amount],
                    balance=user.balance,
                    time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                ))
                return 'Баланс пользователя успешно изменен'
        
        raise ValueError(f"Пользователь {user_id} не найден")

    def view_client_balance(self, 
                            user_id: int, 
                            users: list['BaseUser']) -> 'str | ValueError':
        for user in users:
            if isinstance(user, Client) and user.id == user_id:
                self.actions.log_action(Action(
                    user_id=self.id,
                    action_type='view_balance',
                    input=user_id,
                    role=self.get_role(),
                    output=user.balance.amount,
                    time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                ))
                return f"Баланс пользователя {user.name}: {user.transactions_history.serialize()}"
        raise ValueError(f"Пользователь {user_id} не найден")
class UserManager:
    """
    управление регистрацией, сохранение и загрузкой, входом пользователей
    """
    def __init__(self):
        self._users = []
        self.actions = ActionsHistory()
    
    def _find_user_by_email(self, email: str) -> 'BaseUser | None':
        for user in self._users:
            if user.email == email:
                return user
        return None
    
    def save_users(self, filename: str) -> None:
        data = []
        for user in self._users:
            if user.get_role() == 'client':
                data.append({'id': user.id,
                             'role': user.get_role(),
                             'name': user.name,
                             'email': user.email,
                             'password': user.password,
                             'balance': user.balance.amount,
                             'balance_history': user.transactions_history.serialize(),
                             'exercises_history': [ex.return_data() for ex in user.exercises_history.history],
                             'actions': user.actions.serialize()
                             })
            elif user.get_role() == 'admin':
                data.append({'id': user.id,
                             'role': user.get_role(),
                             'name': user.name,
                             'email': user.email,
                             'password': user.password
                             })
        with open(filename, 'w') as file:
            json.dump(data, file)

    def load_users(self, filename: str) -> None:
        self._users = []
        with open(filename, 'r') as file:
            for row in json.load(file):
                if row['role'] == 'client':
                    client = Client.load_from_json(row)
                    self._users.append(client)
                elif row['role'] == 'admin':
                    admin = Admin.load_from_json(row)
                    self._users.append(admin)
        global USER_ID_COUNTER
        if self._users:
            USER_ID_COUNTER = max(user.id for user in self._users) + 1
        else:
            USER_ID_COUNTER = 0


    def register_client(self, name: str, email: str, password: str) -> 'Client | ValueError':
        
        if self._find_user_by_email(email):
            raise ValueError('Пользователь с таким email уже существует')
        
        client = Client(name, email, password)
        self._users.append(client)

        self.actions.log_action(Action(
            user_id=client.id,
            action_type='register',
            role=client.get_role(),
            input=[name, email, password],
            balance=client.balance.amount,
            time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        ))
        return client

    def register_admin(self, name: str, email: str, password: str) -> 'Admin | ValueError':
        
        if self._find_user_by_email(email):
            raise ValueError('Администратор с таким email уже существует')
        
        admin = Admin(name, email, password)
        self._users.append(admin)
    
        self.actions.log_action(Action(
            user_id=admin.id,
            action_type='register_admin',
            role=admin.get_role(),
            input=[name, email, password],
            time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        ))
        return admin
        

    def login(self, email: str, password: str) -> 'BaseUser | ValueError':
        user = self._find_user_by_email(email)
        if not user:
            raise ValueError('Неверный email')
        elif not user.check_password(password):
            raise ValueError('Неверный пароль')
        return user


class Balance:
    """
    списание, пополнение, проверка баланса
    """
    # стартовый бонус 10
    def __init__(self, start_amount: int = 10):
        self.amount = start_amount
        
    
    def withdraw(self, amount):
        from __main__ import Transaction
        if self.amount < amount:
            raise ValueError('Недостаточно средств')
        self.amount -= amount
        return self.amount

    def deposit(self, amount):
        if isinstance(amount, int) and amount > 0:
            self.amount += amount
            return self.amount
        else:
            raise ValueError('Сумма должна быть положительным числом')
    
    def check_balance(self):
        return self.amount


class Transaction:
    """
    одна операция
    """
    def __init__(self, user_id: int, amount: int, type: str):
        if type not in ("deposit", "withdrawal"):
            raise ValueError("Неверный тип транзакции")
        if amount <= 0:
            raise ValueError("Сумма должна быть положительной")
        self.user_id = user_id
        self.amount = amount
        self.type = type
        self.time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    def return_data(self):
        return {
            'user_id': self.user_id,
            'amount': self.amount,
            'type': self.type,
            'time': self.time
        }   

class TransactionHistory:
    def __init__(self):
        self.history = []
    def log_transaction(self, transaction: Transaction):
        self.history.append(transaction)
    def serialize(self):
        return [t.return_data() for t in self.history]
    


class Model:
    """
    генерация упражнений (аналоги модели)
    """    
    def generate_exercise_1(self, text: str) -> str:
        new_text = text.lower().replace(',', ' ').replace('.', ' ')
        return f"Задание 1 - {random.choice(new_text.split(' '))}"

    def generate_exercise_2(self, text: str) -> str:
        new_text = text.lower().replace(',', ' ').replace('.', ' ')
        return f"Задание 2 - {random.choice(new_text.split(' '))}"
    
    def generate_exercise_3(self, text: str) -> str:
        new_text = text.lower().replace(',', ' ').replace('.', ' ')
        return f"Задание 3 - {random.choice(new_text.split(' '))}"
    
    def generate_exercise_4(self, text: str) -> str:
        new_text = text.lower().replace(',', ' ').replace('.', ' ')
        return f"Задание 4 - {random.choice(new_text.split(' '))}"

class Exercise:
    """
    представляет одно упраженение
    """
    def __init__(self, 
                 task_type: str, 
                 content: str, 
                 timestamp: str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')):
        self.task_type = task_type
        self.content = content
        self.timestamp = timestamp 

    def return_data(self):
        return {
            'task_type': self.task_type,
            'content': self.content,
            'timestamp': self.timestamp
        } 

class ExerciseGenerator:
    """
    генерация всех упражнений (аналоги prediction)
    """
    def __init__(self):
        self.model = Model()

    def generate_exercises(self, text: str) -> list[Exercise]: 
        return [
            Exercise('exercises_1', self.model.generate_exercise_1(text)),
            Exercise('exercises_2', self.model.generate_exercise_2(text)),
            Exercise('exercises_3', self.model.generate_exercise_3(text)),
            Exercise('exercises_4', self.model.generate_exercise_4(text)),
        ]

class ExerciseHistory:
    def __init__(self):
        self.history = []

    def log_generated_exercise(self, exercise: Exercise):
        self.history.append(exercise)

    def serialize(self):
        return [e.return_data() for e in self.history]


class Action:
    def __init__(self, user_id: int, 
                 action_type: str, 
                 role: str, 
                 input=None,
                 output=None,
                 balance=None,
                 time=None):
        self.user_id = user_id
        self.action_type = action_type
        self.role = role
        self.input = input
        self.output = output
        self.balance = balance
        self.time = time or datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    def return_data(self) -> dict:
        return {
            'user_id': self.user_id,
            'action_type': self.action_type,
            'role': self.role,
            'input': self.input,
            'output': self.output,
            'balance': self.balance,
            'time': self.time
        }
    
    @classmethod
    def load_from_json(cls, data: dict) -> 'Action':
        return cls(
            user_id=data['user_id'],
            action_type=data['action'],
            role=data['role'],
            input=data['input'],
            output=data['output'],
            balance=data['balance'],
            time=data['time']
        )

class ActionsHistory:
    def __init__(self):
        self.history = []

    def log_action(self, action: Action):
        self.history.append(action)

    def serialize(self) -> list[dict]:
        return [a.return_data() for a in self.history]
    
    def load_from_list(self, data: list[dict]):
        for act in data:
            self.history.append(Action.load_from_json(act))
    
    def get_all_actions(self):
        return self.history

    def get_actions_by_user_id(self, user_id: int) -> list[dict]:
        return [a for a in self.history if a['user_id'] == user_id]

    def get_actions_by_role(self, role: str) -> list[dict]:
        return [a for a in self.history if a['role'] == role]
    
    def get_actions_by_type(self, action_type: str) -> list[dict]:
        return [a for a in self.history if a['action'] == action_type]
 
    
        
