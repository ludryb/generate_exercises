import json
import logging
from fastapi import FastAPI, UploadFile, File, Depends, HTTPException, status, Form, Request
from sqlmodel import Session, select
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from database.database import get_session
from models.models import BaseUser, Exercise, Transaction
from service.business import Client, UserManager, Admin
from auth.auth import authenticate_combined
from auth.jwt import create_access_token


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

app = FastAPI()
templates = Jinja2Templates(directory="views")

@app.get("/health")
def health():
    return {"status service": "ok"}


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
async def exercises(request: Request,
                    file: UploadFile = File(...),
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
        parsed_exercises = [json.loads(e.content) for e in exercises]
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail=str(e))
    return templates.TemplateResponse('exercises.html', {
        'request': request, 
        'exercises': parsed_exercises
        })


# Общие ручки аутентификации и регистрации
@app.post('/register')
def register_user(name: str = Form(...),  
                  email: str = Form(...),  
                  password: str = Form(...),  
                  phone_number: str = Form(...),  
                  role: str = Form(...),   
                  session: Session = Depends(get_session)):
    mng = UserManager()
    mng.register(name, email, password, phone_number, role, session)
    return RedirectResponse(url="/", status_code=status.HTTP_302_FOUND)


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
    role = token_dict['user'].role
    token = token_dict['access_token']
    response = RedirectResponse(
        url="/dashboard" if role == "client" else "/admin_dashboard", 
        status_code=303
        )
    response.set_cookie(
        key="access_token", 
        value=f"Bearer {token}", 
        httponly=True,
        secure=False, 
        samesite="lax"
    )
    return response

# Операции с балансом
@app.get('/view_balance')
def get_balance(session: Session = Depends(get_session),
                user: BaseUser = Depends(get_current_user)):
    client = Client(user=user)
    return client.view_balance(session)

@app.post('/balance/add_credits')
def add_credits(amount: int = Form(...), session: Session = Depends(get_session),
            user: BaseUser = Depends(get_current_user)):
    client = Client(user=user)
    logger.info(f"Adding {amount} credits to user {user.id}")
    return client.add_credits(amount, session)

@app.post('/balance/change_user_deposit')
def admin_deposit(client_id: int=Form(...), 
                  amount: int=Form(...), 
                  session: Session = Depends(get_session),
                  user: BaseUser = Depends(get_current_user)):
    
    if user.role != "admin":
        raise HTTPException(status_code=403, 
                            detail="Только админ может управлять балансом")
    
    admin = Admin(user=user)
    admin.admin_deposit(client_id, amount, session)
    return RedirectResponse(url="/admin_dashboard", 
                            status_code=status.HTTP_302_FOUND)


# История действий
@app.get('/history/exercises_history_with_cost')
def exercises_history_with_cost(session: Session = Depends(get_session),
                       user: BaseUser = Depends(get_current_user)):
    client = Client(user=user)
    raw_with_cost = client.view_exercise_history_with_cost(session)
    history_with_cost = []
    for item in raw_with_cost:
        try:
            parsed = json.loads(item["output"])
            parsed["cost"] = item["cost"]
            parsed["time"] = item["time"]
            parsed["input"] = item["input"][:100] + "..." if item.get("input") else ""
            history_with_cost.append(parsed)
        except Exception as ex:
            logger.warning(f"Ошибка при обработке истории со стоимостью: {ex}")
            history_with_cost = []
    return history_with_cost

@app.get('/history/exercises_history')
def exercises_history(session: Session = Depends(get_session),
                        user: BaseUser = Depends(get_current_user)):
    client = Client(user=user)
    try:
        raw_history = client.view_exercise_history(session)
        history = []
        for e in raw_history:
            try:
                if e.content:
                    parsed = json.loads(e.content)
                    history.append(parsed)
                else:
                    logger.warning(f"Пустой content в Exercise id={e.id}")
            except Exception as ex:
                logger.warning(f"Некорректный JSON в Exercise id={e.id}: {e.content[:100]}... — {ex}")
    except Exception as ex:
        logger.warning(f"Ошибка в history JSON: {ex}")
        history = []
    return history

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


@app.get("/")
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/dashboard")
def dashboard(request: Request, session: Session = Depends(get_session), user: BaseUser = Depends(get_current_user)):
    balance = get_balance(session, user)
    history = exercises_history(session, user)
    history_with_cost = exercises_history_with_cost(session, user)

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "user": user,
        "balance": balance,
        "exercises": history,
        "exercises_with_cost": history_with_cost
    })

@app.get("/admin_dashboard")
def admin_dashboard(request: Request, 
                    session: Session = Depends(get_session), 
                    user: BaseUser = Depends(get_current_user)):
    if user.role != 'admin':
        raise HTTPException(status_code=403, 
                            detail="Только админ может просматривать админ панель")
    admin = Admin(user=user)
    clients = session.exec(select(BaseUser).where(BaseUser.role == 'client')).all()
    transactions = []
    for cl in clients:
        transactions.append({
            'client_id': cl.id,
            'transactions': admin.view_client_transactions(cl.id, session)
        })

    return templates.TemplateResponse("admin_dashboard.html", {
        "request": request,
        "user": user,
        "client_transactions": transactions
    })
