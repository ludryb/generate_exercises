import logging

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session
from fastapi import Depends, APIRouter, Form, HTTPException, status
from fastapi.responses import RedirectResponse


from database.database import get_session
from service.business import UserManager
from routes.deps import get_user_manager

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

router = APIRouter(prefix="/auth")


# Общие ручки аутентификации и регистрации
@router.post('/registration')
def register_user(
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    phone_number: str = Form(...),
    role: str = Form(...),
    session: Session = Depends(get_session),
    mng: UserManager = Depends(get_user_manager),
):
    logger.info(
            "register email=%s pwd_chars=%d pwd_bytes=%d",
            email, len(password), len(password.encode("utf-8"))
    )
    try:
        mng.register(name, email, password, phone_number, role, session)

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists")
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

    return RedirectResponse(url="/", status_code=status.HTTP_302_FOUND)

@router.post('/logging')
def login_user(
    email: str = Form(...),
    password: str = Form(...),
    session: Session = Depends(get_session),
    mng: UserManager = Depends(get_user_manager),
):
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