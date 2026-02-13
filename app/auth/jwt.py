"""
Создание и проверка токена
"""

import os
import logging
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from fastapi import HTTPException

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.WARNING)

SECRET_TOKEN_KEY = os.getenv("SECRET_TOKEN_KEY", "secret_key_fallback")
ALGORITHM = "HS256"

def create_access_token(user: dict, expires_delta: timedelta | None = None):
    to_encode = user.copy()
    to_encode['sub'] = str(to_encode.get('sub'))
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({
        "exp": expire
        })
    encoded_jwt = jwt.encode(to_encode, SECRET_TOKEN_KEY, ALGORITHM)
    return encoded_jwt

def verify_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_TOKEN_KEY, algorithms=[ALGORITHM])
        logger.info(f"Verified token payload: {payload}")
        return payload
    except JWTError as e:
        logger.warning(f"Token verification failed: {e}")
        raise HTTPException(status_code=401, detail="Invalid or expired token")