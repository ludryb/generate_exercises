import json
import logging

from fastapi import APIRouter, Request, Depends
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from database.database import get_session
from models.models import BaseUser
from service.business import Admin, Balance, Client
from routes.admin import get_admin
from routes.deps import get_current_user, get_client_user


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

router = APIRouter(tags=["html"])
templates = Jinja2Templates(directory="views")


@router.get("/")
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@router.get("/dashboard")
def dashboard(
    request: Request,
    session: Session = Depends(get_session),
    user: BaseUser = Depends(get_current_user),
    client: Client = Depends(get_client_user),
):
    balance = Balance.check_balance(user.id, user.role, session)
    try:
        raw_history = client.view_exercise_history(session)
    except ValueError:
        raw_history = []

    history: list[dict] = []
    for e in raw_history:
        if not getattr(e, "content", None):
            logger.warning("Пустой content в Exercise id=%s", getattr(e, "id", None))
            continue
        try:
            history.append(json.loads(e.content))
        except Exception as ex:
            logger.warning("Некорректный JSON в Exercise id=%s: %s", getattr(e, "id", None), ex)

    try:
        raw_with_cost = client.view_exercise_history_with_cost(session)
    except ValueError:
        raw_with_cost = []

    history_with_cost: list[dict] = []
    for item in raw_with_cost:
        try:
            parsed = json.loads(item["output"])
            parsed["cost"] = item.get("cost")
            parsed["time"] = item.get("time")
            parsed["input"] = (item.get("input") or "")[:100] + "..."
            history_with_cost.append(parsed)
        except Exception as ex:
            logger.warning("Ошибка при обработке истории со стоимостью: %s", ex)

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "balance": balance,
            "exercises": history,
            "exercises_with_cost": history_with_cost,
        },
    )


@router.get("/admin_dashboard")
def admin_dashboard(
    request: Request,
    session: Session = Depends(get_session),
    admin: Admin = Depends(get_admin),
):

    clients = session.exec(select(BaseUser).where(BaseUser.role == "client")).all()
    transactions = []
    for cl in clients:
        transactions.append(
            {
                "client_id": cl.id,
                "transactions": admin.view_client_transactions(cl.id, session),
            }
        )

    return templates.TemplateResponse(
        "admin_dashboard.html",
        {
            "request": request,
            "user": admin,
            "client_transactions": transactions,
        },
    )
