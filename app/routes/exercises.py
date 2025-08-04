import json 
import logging

from fastapi import APIRouter, UploadFile, Depends, HTTPException, status, File, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session

from database.database import get_session
from models.models import BaseUser, Exercise
from routes.user import get_current_user
from service.business import Client


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

router = APIRouter()
templates = Jinja2Templates(directory="views")


# Самая главная ручка генерации упражнений
@router.post('/exercises')
async def exercises(request: Request,
                    file: UploadFile = File(...),
                    session: Session = Depends(get_session),
                    user: BaseUser = Depends(get_current_user)) -> dict:
    if file.content_type != 'text/plain':
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Файл должен быть в формате .txt")
    text = (await file.read()).decode('utf-8').strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Файл пустой или содержит только пробелы")
    client = Client(user=user)
    try:
        exercises: list[Exercise] = client.get_exercises(text, session)
        parsed_exercises = [json.loads(e.content) for e in exercises]
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail=str(e))
    return templates.TemplateResponse('exercises.html', {
        'request': request, 
        'exercises': parsed_exercises
        })