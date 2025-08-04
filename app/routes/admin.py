from fastapi import APIRouter, Depends, HTTPException, status, Form
from fastapi.responses import RedirectResponse
from sqlmodel import Session

from database.database import get_session
from models.models import BaseUser, Transaction
from routes.user import get_current_user
from service.business import Admin


router = APIRouter()


def get_admin(user: BaseUser = Depends(get_current_user)) -> Admin:
    admin = Admin(user=user)
    return admin

@router.post('/users/user/deposit')
def admin_deposit(client_id: int=Form(...), 
                  amount: int=Form(...), 
                  session: Session = Depends(get_session),
                  user: Admin = Depends(get_admin)):
    
    user.admin_deposit(client_id, amount, session)
    return RedirectResponse(url="/admin_dashboard", 
                            status_code=status.HTTP_302_FOUND)

@router.get('/users/user/transactions')
def all_transactions(client_id: int,
                     session: Session = Depends(get_session), 
                     user: Admin = Depends(get_admin)
                    ) -> list[Transaction]:

    return user.view_client_transactions(client_id, session)