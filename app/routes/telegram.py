import logging

from fastapi import APIRouter, Depends, HTTPException,Form
from sqlmodel import Session, select

from auth.jwt import create_access_token
from database.database import get_session
from service.business import UserManager



logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

router = APIRouter()


# телеграмм блок
@router.post('/telegram/auth')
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

@router.post("/telegram/binding")
def bind_chat(chat_id: int = Form(...),
              user_id: int = Form(...),
              session: Session = Depends(get_session)):
    from models.models import TelegramUser

    telegram_user = session.exec(
        select(TelegramUser).where(TelegramUser.chat_id == chat_id)
    ).first()

    if telegram_user:
        telegram_user.user_id = user_id
    else:
        telegram_user = TelegramUser(user_id=user_id, chat_id=chat_id)
        session.add(telegram_user)

    session.commit()
    return {"status": "linked"}

@router.get("/telegram/token")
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