import logging
import json

from fastapi import APIRouter, Depends, HTTPException, status, Form
from sqlmodel import Session, select

from auth.auth import authenticate_combined
from database.database import get_session
from models.models import BaseUser
from service.business import Client


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

router = APIRouter()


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


def get_client(user: BaseUser = Depends(get_current_user)) -> Client:
    return Client(user=user)

# Операции с балансом
@router.get('/users/balance')
def get_balance(session: Session = Depends(get_session),
                client: Client = Depends(get_client)):
    return client.view_balance(session)

@router.post('/users/credits')
def add_credits(amount: int = Form(...), session: Session = Depends(get_session),
            client: Client = Depends(get_client)):
    return client.add_credits(amount, session)


# История действий
@router.get('/users/exercises-history-with-cost')
def exercises_history_with_cost(session: Session = Depends(get_session),
                       client: Client = Depends(get_client)):
    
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

@router.get('/users/exercises-history')
def exercises_history(session: Session = Depends(get_session),
                        client: Client = Depends(get_client)):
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
