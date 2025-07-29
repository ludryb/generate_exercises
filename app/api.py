from fastapi import FastAPI, UploadFile, Depends, HTTPException, status
from sqlmodel import Session, select

from database.database import get_session
from models.models import BaseUser, Exercise, Transaction
from service.business import Client, UserManager, Admin


app = FastAPI()


@app.get("/health")
def health():
    return {"status service": "ok"}


# Заглушка
def get_current_user(session: Session = Depends(get_session)) -> BaseUser:
    users = session.exec(select(BaseUser).where(BaseUser.role == "client")).all()
    for u in users:
        txs = session.exec(select(Transaction).where(Transaction.user_id == u.id)).all()
        balance = sum(t.amount if t.type == "deposit" else -t.amount for t in txs)
        if balance > 10:
            user = u
            break
    else:
        raise HTTPException(status_code=404, detail="Нет клиента с балансом > 10")
    return user

# Самая главная ручка генерации упражнений
@app.post('/generate_exercises/')
async def exercises(file: UploadFile,
                    session: Session = Depends(get_session),
                    user: BaseUser = Depends(get_current_user)) -> dict:
    if file.content_type != 'text/plain':
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Файл должен быть в формате .txt")
    text = (await file.read()).decode('utf-8').strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Файл пустой или содержит только пробелы")
    client = Client(user=user)
    try:
        exercises: list[Exercise] = client.get_exercises(text, session)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail=str(e))
    return {'exercises': [e.content for e in exercises]}


# Общие ручки аутентификации и регистрации
@app.post('/register')
def register_user(name: str, email: str, password: str, role: str,  
                  session: Session = Depends(get_session)):
    mng = UserManager()
    return mng.register(name, email, password, role, session)

@app.post('/login')
def login_user(email: str, password: str, session: Session = Depends(get_session)):
    mng = UserManager()
    return mng.login(email, password, session)


# Операции с балансом
@app.get('/view_balance')
def get_balance(session: Session = Depends(get_session),
                user: BaseUser = Depends(get_current_user)):
    client = Client(user=user)
    return {'balance': client.view_balance(session)}

@app.post('/balance/add_credits')
def add_credits(amount: int, session: Session = Depends(get_session),
            user: BaseUser = Depends(get_current_user)):
    client = Client(user=user)
    return client.add_credits(amount, session)

@app.post('/balance/change_user_deposit')
def admin_deposit(client_id: int, amount: int, 
                  session: Session = Depends(get_session),
                  user: BaseUser = Depends(get_current_user)):
    
    if user.role != "admin":
        raise HTTPException(status_code=403, 
                            detail="Только админ может управлять балансом")
    
    admin = Admin(user=user)
    return admin.admin_deposit(client_id, amount, session)


# История действий
@app.get('/history/exercises_history_with_cost')
def exercises_history_with_cost(session: Session = Depends(get_session),
                       user: BaseUser = Depends(get_current_user)):
    client = Client(user=user)
    return client.view_exercise_history_with_cost(session)

@app.get('/history/exercises_history')
def exercises_history(session: Session = Depends(get_session),
                        user: BaseUser = Depends(get_current_user)):
    client = Client(user=user)
    return client.view_exercise_history(session)

@app.get('/history/user_transactions')
def all_transactions(client_id: int,
                     session: Session = Depends(get_session), 
                     user: BaseUser = Depends(get_current_user)
                    ) -> list[Transaction]:
    if user.role != "admin":
        raise HTTPException(status_code=403, 
                            detail="Только админ может просматривать историю")
    admin = Admin(user=user)
    return admin.view_client_transactions(client_id, session)


@app.post('/init_db')
def init_db():
    from database.database import init_db
    print(init_db())
