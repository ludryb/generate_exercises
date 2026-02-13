import asyncio
import json
import os
from datetime import datetime
import logging
from typing import Optional

from aio_pika import connect_robust, IncomingMessage
from sqlmodel import Session

from database.database import get_engine
from models.models import BaseUser, Action
from service.business import Client, ExerciseGenerator
from service.classification_model import SentencePredictionService, CoralCEFRModel
from service.classification_features import ClassificationFeatureExtractor
from service.nltk_utils import ensure_wordnet

logger = logging.getLogger(__name__)

RABBITMQ_USER = os.getenv("RABBITMQ_USER", "guest")
RABBITMQ_PASS = os.getenv("RABBITMQ_PASS", "guest")
RABBITMQ_QUEUE = os.getenv("RABBITMQ_QUEUE", "queue_task")
RABBITMQ_URL = f"amqp://{RABBITMQ_USER}:{RABBITMQ_PASS}@rabbitmq/"

CEFR_MODEL_PATH = os.getenv("CEFR_MODEL_PATH", "artifacts/coral_cefr_model.pkl")

_sentence_selector: Optional[SentencePredictionService] = None
_exercise_generator: Optional[ExerciseGenerator] = None


def _init_runtime() -> None:
    """Init heavy deps once per process. MUST be called after env is set."""
    global _sentence_selector, _exercise_generator

    if _sentence_selector is not None and _exercise_generator is not None:
        return

    ensure_wordnet(raise_on_error=True, copy_bundled=False)

    cefr_model = CoralCEFRModel.load(CEFR_MODEL_PATH)
    feature_extractor = ClassificationFeatureExtractor()
    _sentence_selector = SentencePredictionService(
        model=cefr_model,
        feature_extractor=feature_extractor,
        batch_size=16,
        sentence_limit=4,
    )
    _exercise_generator = ExerciseGenerator()


async def handle_message(message: IncomingMessage) -> None:
    async with message.process():
        try:
            _init_runtime()

            data = json.loads(message.body.decode("utf-8"))
            user_id = int(data["user_id"])
            input_text = data["input"]
            task_id = data["task_id"]
            target_level = data["target_level"]

            session = Session(get_engine())
            try:
                user = session.get(BaseUser, user_id)
                if not user:
                    return

                session.add(Action(
                    user_id=user.id,
                    transaction_id=None,
                    action_type="task_started",
                    role=user.role,
                    input=json.dumps({"task_id": task_id, "target_level": target_level}),
                    output=None,
                    time=datetime.utcnow(),
                ))
                session.commit()

                client = Client(
                    user,
                    sentence_selector=_sentence_selector,
                    exercise_generator=_exercise_generator,
                )

                client.get_exercises(
                    text=input_text,
                    target_level=target_level,
                    session=session,
                    task_id=task_id,
                )

                session.add(Action(
                    user_id=user.id,
                    transaction_id=None,
                    action_type="task_succeeded",
                    role=user.role,
                    input=json.dumps({"task_id": task_id, "target_level": target_level}),
                    output=None,
                    time=datetime.utcnow(),
                ))
                session.commit()

            except Exception as e:
                session.rollback()
                try:
                    session.add(Action(
                        user_id=user_id,
                        transaction_id=None,
                        action_type="task_failed",
                        role=user.role if "user" in locals() and user else None,
                        input=json.dumps({"task_id": task_id, "target_level": target_level}),
                        output=json.dumps({"error": str(e)}),
                        time=datetime.utcnow(),
                    ))
                    session.commit()
                except Exception:
                    session.rollback()
                return
            finally:
                session.close()

        except Exception as e:
            logger.exception("[X] Error while handling message: %s", e)


async def main() -> None:
    print("[BOOT] consumer main started", flush=True)

    # прогреваем тяжёлое, чтобы упало сразу и лог был понятный
    _init_runtime()

    connection = await connect_robust(RABBITMQ_URL)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=1)
    queue = await channel.declare_queue(RABBITMQ_QUEUE, durable=True)
    await queue.consume(handle_message)

    try:
        await asyncio.Future()
    finally:
        await connection.close()


if __name__ == "__main__":
    asyncio.run(main())
