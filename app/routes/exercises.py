import json 
import logging
import os
import uuid
from io import BytesIO

from aio_pika import connect_robust, Message
from datetime import datetime
from fastapi import APIRouter, UploadFile, Depends, HTTPException, File, Request
from fastapi import Form
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from starlette.responses import RedirectResponse, JSONResponse, StreamingResponse
from typing import Literal
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem

from database.database import get_session
from models.models import BaseUser, Exercise, Action
from routes.deps import get_current_user


RABBITMQ_USER=os.getenv('RABBITMQ_USER', 'guest')
RABBITMQ_PASS=os.getenv('RABBITMQ_PASS', 'guest')
RABBITMQ_QUEUE=os.getenv('RABBITMQ_QUEUE', 'queue_task')

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

router = APIRouter()
templates = Jinja2Templates(directory="views")
CEFRLevel = Literal["A1","A2","B1","B2","C1","C2"]

# Добавление упражнений в очередь
# Это продюсер, который отправляет сообщение в очередь
@router.post('/exercises')
async def enqueue_exercise(file: UploadFile = File(...),
                           target_level: CEFRLevel = Form(...), 
                           user: BaseUser = Depends(get_current_user)):

    if file.content_type != 'text/plain':
        raise HTTPException(status_code=400, detail="Файл должен быть в формате .txt")
    
    text = (await file.read()).decode('utf-8').strip()
    if not text:
        raise HTTPException(status_code=400, detail="Файл пустой")
    task_id = str(uuid.uuid4())
    connection = await connect_robust(f"amqp://{RABBITMQ_USER}:{RABBITMQ_PASS}@rabbitmq/")
    channel = await connection.channel()
    await channel.declare_queue(RABBITMQ_QUEUE, durable=True)
    await channel.default_exchange.publish(
        Message(json.dumps({
            "user_id": user.id,
            "input": text,
            "target_level": target_level,
            "task_id": task_id
        }).encode()),
        routing_key=RABBITMQ_QUEUE
    )
    session_publish = next(get_session())
    try:
        session_publish.add(
            Action(
                user_id=user.id,
                action_type="task_enqueued",
                role=user.role,
                input=json.dumps({"task_id": task_id, "target_level": target_level}),
                time=datetime.now()
            )
        )
        session_publish.commit()
    except Exception as e:
        session_publish.rollback()
        logger.error(f"Error while adding action: {e}")
    finally:
        session_publish.close()
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=303)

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
            last_action = session.exec(
                select(Action)
                .where(
                    Action.input.contains(f'"task_id": "{task_id}"'),
                    Action.action_type.in_((
                        "task_enqueued", "task_started", 
                        "task_succeeded", "task_failed")),
                )
                .order_by(Action.time.desc())
            ).first()
            if last_action and last_action.action_type == "task_started":
                status = "running"
                error = None
            elif last_action and last_action.action_type == "task_failed":
                status = "fail"
                try:
                    out = json.loads(last_action.output) if last_action.output else {}
                    error = out.get("error")
                except Exception as e:
                    error = last_action.output
            elif last_action and last_action.action_type == "task_succeeded":
                status = "done"
                error = None
            else:
                status = "pending"
                error = None
            return JSONResponse({
                "status": status, 
                "ready": status == "done", 
                "error": error
                })
        return templates.TemplateResponse(
            "worker.html",
            {"request": request, "task_id": task_id},
        )
    
    if is_ajax:
        return JSONResponse({"status": "done", 
                             "ready": True})

    parsed = []
    for e in exercises:
        try:
            parsed.append(json.loads(e.content))
        except Exception as err:
            logger.error("Bad exercise JSON (id=%s): %s", getattr(e, 'id', None), err)
            continue
    return templates.TemplateResponse("exercises.html", 
                                      {"request": request, "exercises": parsed,
                                       "task_id": task_id
                                       })


@router.get("/tasks/{task_id}/pdf")
async def download_exercises_pdf(
    task_id: str,
    session: Session = Depends(get_session),
):
    exercises = session.exec(
        select(Exercise).where(Exercise.task_id == task_id)
    ).all()

    if not exercises:
        raise HTTPException(status_code=404, detail="Exercises for this task are not ready yet")

    parsed = []
    for e in exercises:
        try:
            parsed.append(json.loads(e.content))
        except Exception as err:
            logger.error("Bad exercise JSON (id=%s): %s", getattr(e, 'id', None), err)
            continue

    if not parsed:
        raise HTTPException(status_code=500, detail="Unable to build PDF: invalid exercise data")

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    story = [Paragraph(f"Exercises for task {task_id}", styles["Title"]), Spacer(1, 12)]

    for idx, ex in enumerate(parsed, 1):
        title = ex.get("title") or f"Exercise {idx}"
        question = ex.get("question") or ""
        options = ex.get("options") or []
        # answer = ex.get("answer") or ""

        story.append(Paragraph(f"{idx}. {title}", styles["Heading2"]))
        if question:
            story.append(Paragraph(str(question), styles["BodyText"]))
            story.append(Spacer(1, 6))

        if options:
            story.append(Paragraph("Options:", styles["BodyText"]))
            option_items = [
                ListItem(Paragraph(str(opt), styles["BodyText"]))
                for opt in options
            ]
            story.append(ListFlowable(option_items, bulletType="bullet"))
            story.append(Spacer(1, 6))

        story.append(Paragraph("Correct answer:", styles["BodyText"]))
        # if answer:
        #     story.append(Paragraph(str(answer), styles["BodyText"]))
        story.append(Spacer(1, 12))

    doc.build(story)
    buffer.seek(0)

    filename = f"exercises_{task_id}.pdf"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return StreamingResponse(buffer, media_type="application/pdf", headers=headers)
