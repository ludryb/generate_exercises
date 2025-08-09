import logging

from sqlmodel import Session
from fastapi import Depends, APIRouter, Form, HTTPException, status
from fastapi.responses import RedirectResponse


from database.database import get_session
from service.business import UserManager


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

router = APIRouter(prefix="/auth")


# Общие ручки аутентификации и регистрации
@router.post('/registration')
def register_user(name: str = Form(...),  
                  email: str = Form(...),  
                  password: str = Form(...),  
                  phone_number: str = Form(...),  
                  role: str = Form(...),   
                  session: Session = Depends(get_session)):
    mng = UserManager()
    mng.register(name, email, password, phone_number, role, session)
    return RedirectResponse(url="/", status_code=status.HTTP_302_FOUND)

@router.post('/logging')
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