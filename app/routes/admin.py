from fastapi import APIRouter, Depends, HTTPException, status, Form
from fastapi.responses import RedirectResponse
from sqlmodel import Session

from database.database import get_session
from models.models import BaseUser, Transaction
from routes.user import get_current_user
from service.business import Admin


router = APIRouter(prefix="/users/user")


def get_admin(user: BaseUser = Depends(get_current_user)) -> Admin:
    if user.role != 'admin':
        raise HTTPException(status_code=403, detail="Forbidden")
    admin = Admin(user=user)
    return admin

@router.post('/deposit')
def admin_deposit(client_id: int=Form(...), 
                  amount: int=Form(...), 
                  session: Session = Depends(get_session),
                  user: Admin = Depends(get_admin)):
    
    user.admin_deposit(client_id, amount, session)
    return RedirectResponse(url="/admin_dashboard", 
                            status_code=status.HTTP_302_FOUND)

@router.get('/transactions')
def all_transactions(client_id: int,
                     session: Session = Depends(get_session), 
                     user: Admin = Depends(get_admin)
                    ) -> list[Transaction]:

    return user.view_client_transactions(client_id, session)