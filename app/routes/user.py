import logging
import json

from fastapi import APIRouter, Depends, Form
from sqlmodel import Session
from database.database import get_session
from models.models import BaseUser
from service.business import Client, Balance
from routes.deps import get_client_user, get_current_user

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

router = APIRouter(prefix="/users")

# Операции с балансом
@router.get("/balance")
def get_balance(
    session: Session = Depends(get_session),
    user: BaseUser = Depends(get_current_user),
):
    return Balance.check_balance(user.id, user.role, session)

@router.post("/credits")
def add_credits(
    amount: int = Form(...),
    session: Session = Depends(get_session),
    user: BaseUser = Depends(get_current_user),
):
    return Balance.deposit(user.id, amount, user.role, session)

# История действий
@router.get('/exercises-history-with-cost')
def exercises_history_with_cost(session: Session = Depends(get_session),
                       client: Client = Depends(get_client_user)):
    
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

@router.get('/exercises-history')
def exercises_history(session: Session = Depends(get_session),
                        client: Client = Depends(get_client_user)):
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
