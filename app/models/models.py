from datetime import datetime
from sqlmodel import SQLModel, Field
from typing import Optional


class BaseUser(SQLModel, table=True):
    id: int = Field(default=None, primary_key=True)
    name: str
    email: str
    password: str
    role: str

class Transaction(SQLModel, table=True):
    id: int = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="baseuser.id")
    amount: int
    type: str
    time: datetime

class Action(SQLModel, table=True):
    id: int = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="baseuser.id")
    transaction_id: Optional[int] = Field(default=None, foreign_key="transaction.id")
    action_type: str
    role: str
    input: str
    output: Optional[str]
    time: datetime

class Exercise(SQLModel, table=True):
    id: int = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="baseuser.id")
    task_type: str
    content: str
    created_at: datetime
