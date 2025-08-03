"""
Излвечение токена из заголовка,
проверка его на влидность, выдача юзера

"""

from fastapi import HTTPException, Depends
from fastapi.security import OAuth2PasswordBearer
from auth.jwt import verify_token
from auth.cookie_token import OAuth2PasswordBearerWithCookie

oauth2_scheme_header = OAuth2PasswordBearer(tokenUrl="token", auto_error=False)

async def authenticate(token: str = Depends(oauth2_scheme_header)):
    user = verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user

oauth2_scheme_cookie = OAuth2PasswordBearerWithCookie(tokenUrl="token", auto_error=False)

async def authenticate_cookie(token: str = Depends(oauth2_scheme_cookie)):
    if not token:
        raise HTTPException(status_code=401, detail="No token provided")
    token = token.removeprefix('Bearer ').strip()
    user = verify_token(token)
    if not user or not isinstance(user, dict):
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return user


async def authenticate_combined(
    cookie_token: str = Depends(oauth2_scheme_cookie),
    header_token: str = Depends(oauth2_scheme_header)
):
    token = header_token or cookie_token
    if not token:
        raise HTTPException(status_code=401, detail="No token provided")

    token = token.removeprefix("Bearer ").strip()
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token {payload}")
    return payload
