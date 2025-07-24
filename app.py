import json, random, re, hashlib
from datetime import datetime

USER_ID_COUNTER = 0
USER_FILENAME = 'users.json'


class Exercise:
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
    генерация упражнений и выгрузка куда-нибудь
    """
    def __init__(self) -> None:
        self.exercises_1 = ''
        self.exercises_2 = ''
        self.exercises_3 = ''
        self.exercises_4 = ''
    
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

    def generate_exercises(self, text: str) -> list[Exercise]: 
        self.exercises_1 = self.generate_exercise_1(text)
        self.exercises_2 = self.generate_exercise_2(text)
        self.exercises_3 = self.generate_exercise_3(text)
        self.exercises_4 = self.generate_exercise_4(text)
        
        return [
            Exercise('exercises_1', self.exercises_1),
            Exercise('exercises_2', self.exercises_2),
            Exercise('exercises_3', self.exercises_3),
            Exercise('exercises_4', self.exercises_4),
        ]

class BaseUser:
    """	
    паспорт базового юзера
    """
    def __init__(self, name: str, email: str, password: str, 
                 hash_pass: bool = False) -> None:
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

class Client(BaseUser):
    """	
    загрузка текста, получение упражнений
    без генерации упражнений
    """
    def __init__(self, name: str, email: str, password: str) -> None:
        super().__init__(name, email, password)
        self.balance = Balance()
        self.exercises = ExerciseGenerator()
        self.exercises_history = []
        self.actions = []
        self.actions.append({
            'user_id': self.id,
            'action': 'register',
            'balance': self.balance.amount,
            'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        })

    def get_role(self) -> str:
        return 'client'
    
    def get_exercises(self, sentences: str) -> list[Exercise]:
        price = 10 
        self.balance.withdraw(price)
        user_exercises = self.exercises.generate_exercises(sentences)
        self.exercises_history.append([ex.return_data() for ex in user_exercises])

        self.actions.append({
            'user_id': self.id,
            'action': 'get_exercises',
            'balance': self.balance.amount,
            'input': sentences,
            'output': user_exercises,
            'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        })
        return user_exercises


class Admin(BaseUser):
    """
    управление пользователями(создание, удаление, изменение), балансом
    только авторизация 
    нет баланса, упражнений
    """
    def __init__(self, name: str, email: str, password: str) -> None:
        super().__init__(name, email, password)
        self.actions = []
        self.actions.append({
            'user_id': self.id,
            'action': 'register',
            'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        })
    def get_role(self) -> str:
        return 'admin'

class UserManager:
    """
    управление регистрацией и входом пользователей
    """
    def __init__(self):
        self._users = []
    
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
                             'balance_history': user.balance.history,
                             'exercises_history': user.exercises_history,
                             'actions': user.actions})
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
                    client = Client(
                        row['name'], 
                        row['email'], 
                        row['password']
                    )
                    client.balance.amount = row['balance']
                    client.exercises_history = row.get('exercises_history', [])
                    client.balance.history = row.get('balance_history', [])
                    self._users.append(client)
                elif row['role'] == 'admin':
                    admin = Admin(
                        row['name'], 
                        row['email'], 
                        row['password']
                    )
                    self._users.append(admin)
        global USER_ID_COUNTER
        if self._users:
            USER_ID_COUNTER = max(user.id for user in self._users) + 1
        else:
            USER_ID_COUNTER = 0


    def register_client(self, name: str, email: str, password: str) -> Client:
        if self._find_user_by_email(email):
            raise ValueError('Пользователь с таким email уже существует')
        client = Client(name, email, password)
        self._users.append(client)
        return client

    def register_admin(self, name: str, email: str, password: str) -> Admin:
        if self._find_user_by_email(email):
            raise ValueError('Администратор с таким email уже существует')
        admin = Admin(name, email, password)
        self._users.append(admin)
        return admin

    def login(self, email: str, password: str) -> 'BaseUser | ValueError':
        user = self._find_user_by_email(email)
        if not user or user.password != password:
            raise ValueError('Неверный email или пароль')
        return user



class Balance:
    """
    списание, пополнение, проверка баланса
    """
    # стартовый бонус 10
    def __init__(self, start_amount: int = 10):
        self.amount = start_amount
        self.history = [{'amount': start_amount, 'type': 'initial'}]
    
    def withdraw(self, amount):
        from __main__ import Transaction
        if self.amount < amount:
            raise ValueError('Недостаточно средств')
        self.amount -= amount
        self.history.append(Transaction(user_id=0, 
                                        amount=amount, 
                                        type='withdrawal').return_data())
        return self.amount

    def deposit(self, amount):
        if isinstance(amount, int) and amount > 0:
            self.amount += amount
            self.history.append(Transaction(user_id=0, 
                                            amount=amount, 
                                            type='deposit').return_data())
            return self.amount
        else:
            raise ValueError('Сумма должна быть положительным числом')
    
    def check_balance(self):
        return self.amount
    
    def get_history(self):
        return self.history

class Transaction:
    def __init__(self, user_id: int, amount: int, type: str):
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



 
    
        
# Test
def test_balance():
    b = Balance()
    assert b.amount == 10
    b.deposit(20)
    assert b.amount == 30
    b.withdraw(5)
    assert b.amount == 25
    assert len(b.history) == 3
    print('+++++Тест баланса пройден')

def test_transaction():
    t = Transaction(1, 100, "deposit")
    d = t.return_data()
    assert d["user_id"] == 1
    assert d["amount"] == 100
    assert d["type"] == "deposit"
    assert "time" in d
    print('+++++Тест транзакций пройден')

def test_exercise():
    ex = Exercise("exercise_1", "gfgddgdg")
    d = ex.return_data()
    assert d["task_type"] == "exercise_1"
    assert d["content"] == "gfgddgdg"
    assert "timestamp" in d
    print('+++++Тест упражнений пройден')

def test_exercise_generator():
    g = ExerciseGenerator()
    result = g.generate_exercises("gbebgr grbergb thyjhbgvfdc ff")
    assert isinstance(result, list)
    assert len(result) == 4
    assert all(isinstance(ex, Exercise) for ex in result)
    print('+++++Тест генератора пройден')

def test_user_registration_and_login():
    manager = UserManager()
    name, email, password = "TestUser", "testuser@example.com", "test1234"
    user = manager.register_client(name, email, password)
    assert user.name == name
    assert manager.login(email, password) == user
    print('+++++Тест регистрации/авторизации пройден')


if __name__ == '__main__':

    test_balance()
    test_transaction()
    test_exercise()
    test_exercise_generator()
    test_user_registration_and_login()


    
