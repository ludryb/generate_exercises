from app.main import Balance, Transaction, TransactionHistory, Exercise 
from app.main import ExerciseGenerator, UserManager
# Test
def test_balance():
    b = Balance()
    assert b.amount == 10
    b.deposit(20)
    assert b.amount == 30
    b.withdraw(5)
    assert b.amount == 25
    print('+++++Тест баланса пройден')


# Test: Пополнение отрицательной суммы
def test_balance_deposit_negative():
    b = Balance()
    try:
        b.deposit(-10)
        assert False, "Должна быть ошибка при отрицательном пополнении"
    except ValueError:
        pass


# Test: Снятие при недостаточном балансе
def test_balance_insufficient_funds():
    b = Balance()
    try:
        b.withdraw(1000)
        assert False, "Должна быть ошибка при недостаточном балансе"
    except ValueError:
        pass

def test_transaction():
    history = TransactionHistory()
    t = Transaction(1, 100, "deposit")
    history.log_transaction(t)
    data = history.serialize()
    assert len(data) == 1
    assert data[0]["user_id"] == 1
    assert data[0]["amount"] == 100
    assert data[0]["type"] == "deposit"
    assert "time" in data[0]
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

def test_exercise_history():
    from app.main import ExerciseHistory
    history = ExerciseHistory()
    ex = Exercise("type", "data")
    history.log_generated_exercise(ex)
    assert len(history.history) == 1
    assert history.serialize()[0]["task_type"] == "type"
    assert history.serialize()[0]["content"] == "data"
    assert "timestamp" in history.serialize()[0]
    print('+++++Тест истории упражнений пройден')


def test_admin_registration():
    manager = UserManager()
    name, email, password = "AdminUser", "admin@example.com", "adminpass1"
    admin = manager.register_admin(name, email, password)
    assert admin.get_role() == "admin"
    assert manager.login(email, password) == admin
    print('+++++Тест регистрации/авторизации администратора пройден')


def test_client_get_exercises():
    manager = UserManager()
    client = manager.register_client("ExClient", "ex@example.com", "pass1234")
    initial_balance = client.balance.amount
    client.get_exercises("Some text")
    assert len(client.exercises_history.history) == 4
    assert client.balance.amount == initial_balance - 10
    print('+++++Тест получения упражнений клиентом пройден')

def test_client_registration_and_login():
    manager = UserManager()
    name, email, password = "TestUser", "testuser@example.com", "test1234"
    user = manager.register_client(name, email, password)
    assert user.name == name
    assert manager.login(email, password) == user
    print('+++++Тест регистрации/авторизации клиента пройден')


if __name__ == '__main__':

    test_balance()
    test_transaction()
    test_exercise()
    test_exercise_generator()
    test_balance_deposit_negative()
    test_balance_insufficient_funds()
    test_exercise_history()
    test_admin_registration()
    test_client_get_exercises()
    test_client_registration_and_login()