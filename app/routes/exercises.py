import json 
import logging
import os
import uuid

from aio_pika import connect_robust, Message
from fastapi import APIRouter, UploadFile, Depends, HTTPException, status, File, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from starlette.responses import RedirectResponse, JSONResponse

from database.database import get_session
from models.models import BaseUser, Exercise
from routes.user import get_current_user
from service.business import Client

RABBITMQ_USER=os.getenv('RABBITMQ_USER', 'guest')
RABBITMQ_PASS=os.getenv('RABBITMQ_PASS', 'guest')

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

router = APIRouter()
templates = Jinja2Templates(directory="views")


# Добавление упражнений в очередь
# Это продюсер, который отправляет сообщение в очередь
@router.post('/exercises')
async def enqueue_exercise(file: UploadFile = File(...),
                           user: BaseUser = Depends(get_current_user)):

    if file.content_type != 'text/plain':
        raise HTTPException(status_code=400, detail="Файл должен быть в формате .txt")
    
    text = (await file.read()).decode('utf-8').strip()
    if not text:
        raise HTTPException(status_code=400, detail="Файл пустой")
    task_id = str(uuid.uuid4())
    connection = await connect_robust(f"amqp://{RABBITMQ_USER}:{RABBITMQ_PASS}@rabbitmq/")
    channel = await connection.channel()
    await channel.declare_queue("generate_tasks", durable=True)
    await channel.default_exchange.publish(
        Message(json.dumps({
            "user_id": user.id,
            "input": text,
            "task_id": task_id
        }).encode()),
        routing_key="generate_tasks"
    )
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=302)

# фронт ожидания результата
@router.get('/tasks/{task_id}')
async def get_task_result(
    task_id: str,
    request: Request,
    session: Session = Depends(get_session)
):

    exercises = session.exec(
        select(Exercise).where(Exercise.task_id == task_id)
    ).all()
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if not exercises:
        if is_ajax:
            return JSONResponse({"ready": False})
        return templates.TemplateResponse(
            "worker.html",
            {"request": request, "task_id": task_id},
        )
    
    if is_ajax:
        return JSONResponse({"ready": True})

    parsed = [json.loads(e.content) for e in exercises]
    return templates.TemplateResponse("exercises.html", {"request": request, "exercises": parsed})

