# routes/html.py
from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from database.database import get_session
from models.models import BaseUser
from service.business import Admin
from routes.admin import get_admin
from routes.user import get_client, get_balance, exercises_history, exercises_history_with_cost



router = APIRouter(tags=["html"])
templates = Jinja2Templates(directory="views")


@router.get("/")
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@router.get("/dashboard")
def dashboard(request: Request, 
              session: Session = Depends(get_session), 
              user: BaseUser = Depends(get_client)):
    
    balance = get_balance(session, user)
    try:
        history = exercises_history(session, user)
    except ValueError:
        history = []

    try:
        history_with_cost = exercises_history_with_cost(session, user)
    except ValueError:
        history_with_cost = []

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "user": user,
        "balance": balance,
        "exercises": history,
        "exercises_with_cost": history_with_cost
    })

@router.get("/admin_dashboard")
def admin_dashboard(request: Request, 
                    session: Session = Depends(get_session), 
                    admin: BaseUser = Depends(get_admin)):
    
    clients = session.exec(select(BaseUser).where(BaseUser.role == 'client')).all()
    transactions = []
    for cl in clients:
        transactions.append({
            'client_id': cl.id,
            'transactions': admin.view_client_transactions(cl.id, session)
        })

    return templates.TemplateResponse("admin_dashboard.html", {
        "request": request,
        "user": admin,
        "client_transactions": transactions
    })
