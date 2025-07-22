import json, random, re

USER_ID_COUNTER = 0
USER_FILENAME = 'users.json'

class BaseUser:
    """	
    паспорт базового юзера
    """
    def __init__(self, name: str, email: str, password: str) -> None:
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
        self.password = password

class Client(BaseUser):
    """	
    загрузка текста, получение упражнений
    без генерации упражнений
    """
    def __init__(self, name: str, email: str, password: str) -> None:
        super().__init__(name, email, password)
        self.balance = Balance()
        self.exercises = ExerciseGenerator()

    def get_exercises(self, sentences: str) -> dict:
        price = 10
        self.balance.withdraw(price)    
        return self.exercises.generate_exercises(sentences)
    
    def add_money(self, amount: int) -> None:
        self.balance.deposit(amount)


class Admin(BaseUser):
    """
    управление пользователями(создание, удаление, изменение), балансом
    только авторизация 
    нет баланса, упражнений
    """
    def __init__(self, name: str, email: str, password: str) -> None:
        super().__init__(name, email, password)
    
    def add_money_to_user(self, user: BaseUser, amount: int) -> None:
        if not isinstance(user, Client):
            raise ValueError('Пользователь не является клиентом')
        user.balance.deposit(amount)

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
            if isinstance(user, Client):
                data.append({'id': user.id, 
                             'name': user.name, 
                             'email': user.email, 
                             'password': user.password,
                             'balance': user.balance.amount,
                             'role': 'client'})
            elif isinstance(user, Admin):
                data.append({'id': user.id, 
                             'name': user.name, 
                             'email': user.email, 
                             'password': user.password,
                             'role': 'admin'})     
        with open(filename, 'w') as file:
            json.dump(data, file)
    
    def load_users(self, filename: str) -> None:
        self._users = []
        with open(filename, 'r') as file:
            for row in json.load(file):
                if row['role'] == 'client':
                    client = Client(row['name'], row['email'], row['password'])
                    client.balance.amount = row['balance']
                    self._users.append(client)
                elif row['role'] == 'admin':
                    admin = Admin(row['name'], row['email'], row['password'])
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
    def __init__(self, start_amount: int = 10):
        self.amount = start_amount
        self.history = [{'amount': start_amount, 'type': 'initial'}]
    
    def withdraw(self, amount):
        if self.amount < amount:
            raise ValueError('Недостаточно средств')
        self.amount -= amount
        self.history.append({'amount': amount, 'type': 'withdrawal'})
        return self.amount
    
    def deposit(self, amount):
        if isinstance(amount, int) and amount > 0:
            self.amount += amount
            self.history.append({'amount': amount, 'type': 'deposit'})
            return self.amount
        else:
            raise ValueError('Сумма должна быть положительным числом')
    
    def check_balance(self):
        return self.amount
    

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

    def generate_exercises(self, text: str) -> dict: 
        self.exercises_1 = self.generate_exercise_1(text)
        self.exercises_2 = self.generate_exercise_2(text)
        self.exercises_3 = self.generate_exercise_3(text)
        self.exercises_4 = self.generate_exercise_4(text)
        
        return {'exercises_1': self.exercises_1,
                'exercises_2': self.exercises_2,
                'exercises_3': self.exercises_3,
                'exercises_4': self.exercises_4}
    
    
        
if __name__ == '__main__':
    def run_test():
        manager = UserManager()
        manager.load_users(USER_FILENAME) 
        # manager.register_client("user1", "user1@test.com", "user1234")
        # manager.register_admin("aDmin", "admin@test.com", "admin1234")
        manager.save_users(USER_FILENAME)

        print('ok register_client, register_admin, save_users')

        new_manager = UserManager()
        new_manager.load_users(USER_FILENAME)
        print('ok load_users')

        user = new_manager.login("user1@test.com", "user1234")
        print(f"Вошли как: {user.name}, id: {user.id}, баланс: {user.balance.amount}")
        user.add_money(20)
        print(f"Пополнение: {user.balance.amount}")
        user.balance.withdraw(5)
        print(f"После списания: {user.balance.amount}")

        result = user.get_exercises('I get a lot of cold emails asking to interview for a role')
        print("Упражнения:", result)

run_test()
    

    

