import logging
from fastapi import FastAPI, UploadFile, Depends, HTTPException, status, Form
from sqlmodel import Session, select
from fastapi.responses import JSONResponse

from database.database import get_session
from models.models import BaseUser, Exercise, Transaction
from service.business import Client, UserManager, Admin
from auth.auth import authenticate_combined
from auth.jwt import create_access_token


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

app = FastAPI()


@app.get("/health")
def health():
    return {"status service": "ok"}


# # Заглушка
# def get_current_user(session: Session = Depends(get_session)) -> BaseUser:
#     users = session.exec(select(BaseUser).where(BaseUser.role == "client")).all()
#     for u in users:
#         txs = session.exec(select(Transaction).where(Transaction.user_id == u.id)).all()
#         balance = sum(t.amount if t.type == "deposit" else -t.amount for t in txs)
#         if balance > 10:
#             user = u
#             break
#     else:
#         raise HTTPException(status_code=404, detail="Нет клиента с балансом > 10")
#     return user

def get_current_user(
        session: Session = Depends(get_session),
        token_dict: dict = Depends(authenticate_combined),
) -> 'BaseUser | None':
    id = token_dict.get('sub')
    logger.info(f"Token payload: {token_dict}")
    if not id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid token")
    user = session.exec(select(BaseUser).where(BaseUser.id == id)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="User not found")
    logger.info(f"Token payload: {token_dict}")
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
def register_user(name: str, 
                  email: str, 
                  password: str, 
                  phone_number: str, 
                  role: str,  
                  session: Session = Depends(get_session)):
    mng = UserManager()
    return mng.register(name, email, password, phone_number, role, session)

@app.post('/login')
def login_user(
    email: str = Form(...), 
    password: str = Form(...), 
    session: Session = Depends(get_session)
    ):
    mng = UserManager()
    try:
        token_dict = mng.login(email, password, session)
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))
    
    token = token_dict['access_token']
    user = token_dict['user']
    response = JSONResponse(content={
        "message": "Login successful",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role
        }
    })
    response.set_cookie(
        key="access_token", 
        value=f"Bearer {token}", 
        httponly=True,
        secure=True, 
        samesite="lax"
    )
    return response

# Операции с балансом
@app.get('/view_balance')
def get_balance(session: Session = Depends(get_session),
                user: BaseUser = Depends(get_current_user)):
    client = Client(user=user)
    return {'balance': client.view_balance(session)}

@app.post('/balance/add_credits')
def add_credits(amount: int = Form(...), session: Session = Depends(get_session),
            user: BaseUser = Depends(get_current_user)):
    client = Client(user=user)
    logger.info(f"Adding {amount} credits to user {user.id}")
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

# телеграмм блок

@app.post('/telegram/login_by_phone')
def login_by_phone(phone_number: str = Form(...),
                   session: Session = Depends(get_session)):
    mng = UserManager()
    try:
        token_dict = mng.login_by_phone(phone_number, session)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))

    return {
        "access_token": token_dict['access_token'],
        "token_type": "bearer",
        "user_id": token_dict['user'].id,
        "email": token_dict['user'].email,
        "role": token_dict['user'].role
    }

@app.post("/telegram/bind_chat")
def bind_chat(chat_id: int = Form(...),
              user_id: int = Form(...),
              session: Session = Depends(get_session)):
    from models.models import TelegramUser

    telegram_user = session.exec(
        select(TelegramUser).where(TelegramUser.chat_id == chat_id)
    ).first()

    if telegram_user:
        telegram_user.user_id = user_id  # обновление
    else:
        telegram_user = TelegramUser(user_id=user_id, chat_id=chat_id)
        session.add(telegram_user)

    session.commit()
    return {"status": "linked"}

@app.get("/telegram/token")
def get_token(chat_id: int,
                      session: Session = Depends(get_session)):
    from models.models import TelegramUser

    link = session.exec(
        select(TelegramUser).where(TelegramUser.chat_id == chat_id)
    ).first()
    if not link:
        raise HTTPException(status_code=401, detail="Пользователь не найден")

    token = create_access_token({"sub": link.user_id})
    return {"access_token": token}
