import logging


from fastapi import Depends, HTTPException, status
from sqlmodel import Session, select

from auth.auth import authenticate_combined
from database.database import get_session
from models.models import BaseUser
from service.business import Client, ClientFactory, UserManager
from service.providers import make_client_factory, get_sentence_selector


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

def get_current_user(
    session: Session = Depends(get_session),
    token_dict: dict = Depends(authenticate_combined),
) -> BaseUser:
    user_id = token_dict.get("sub")
    try:
        user_id_int = int(user_id)
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = session.exec(select(BaseUser).where(BaseUser.id == user_id_int)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user

def get_client_factory() -> ClientFactory:
    selector = get_sentence_selector()
    return make_client_factory(selector)

def get_user_manager(
    client_factory: ClientFactory = Depends(get_client_factory),
) -> UserManager:
    return UserManager(client_factory=client_factory)

def get_client_user(
    user: BaseUser = Depends(get_current_user),
    client_factory: ClientFactory = Depends(get_client_factory),
) -> Client:
    if user.role != "client":
        raise HTTPException(status_code=403, detail="Forbidden")
    c = client_factory(user)
    # ЖЁСТКАЯ ДИАГНОСТИКА
    logger.error("get_client_user: user type=%s module=%s", type(user), type(user).__module__)
    logger.error("get_client_user: client_factory=%r module=%s", client_factory, getattr(client_factory, "__module__", None))
    logger.error("get_client_user: produced type=%s module=%s repr=%r", type(c), type(c).__module__, c)

    # ПРЕДОХРАНИТЕЛЬ: если вдруг вернули не Client — падаем сразу и понятно
    if not hasattr(c, "view_exercise_history_with_cost"):
        raise RuntimeError(
            f"ClientFactory returned wrong object: {type(c)} from {type(c).__module__}"
        )
    return c
    return client_factory(user)
