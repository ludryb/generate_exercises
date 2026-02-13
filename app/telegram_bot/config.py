from typing import Dict

user_tokens: Dict[int, str] = {}

def set_token(user_id: int, token: str):
    user_tokens[user_id] = token

def get_token(user_id: int) -> str | None:
    return user_tokens.get(user_id)