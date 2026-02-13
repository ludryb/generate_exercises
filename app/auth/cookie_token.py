"""
Фикс оригинального класса из fastapi для использования в куках
"""

from typing import Optional
from fastapi.security import OAuth2
from fastapi.security.utils import get_authorization_scheme_param
from fastapi import Request, HTTPException, status
from fastapi.openapi.models import OAuthFlows as OAuth2FlowsModel
from database.config import get_settings

SETTINGS = get_settings()


class OAuth2PasswordBearerWithCookie(OAuth2):
    def __init__(self, 
                 tokenUrl: str, 
                 scheme_name: Optional[str] = None, 
                 scopes: Optional[dict] = None, 
                 description: Optional[str] = None,
                 auto_error: bool = True):
        if not scopes:
            scopes = {}
        flows = OAuth2FlowsModel(password={
            "tokenUrl": tokenUrl,
            "scopes": scopes
        })
        super().__init__(flows=flows, 
                         scheme_name=scheme_name, 
                         description=description,
                         auto_error=auto_error)

    async def __call__(self, request: Request) -> Optional[str]:

        authorization: str = request.cookies.get(SETTINGS.cookie_name)
        scheme, param = get_authorization_scheme_param(authorization)
        if not authorization or scheme.lower() != "bearer":
            if self.auto_error:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Not authenticated",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            return None
        return param