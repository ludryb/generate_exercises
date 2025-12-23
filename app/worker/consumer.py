import asyncio
import json
import os
from datetime import datetime

from aio_pika import connect_robust, IncomingMessage
from sqlmodel import Session

from database.database import get_engine
from models.models import BaseUser, Action
from service.business import Client, ExerciseGenerator
from service.classification_model import SentencePredictionService, CoralCEFRModel
from service.classification_features import ClassificationFeatureExtractor

def _ensure_wordnet() -> None:
    """Download NLTK wordnet at runtime if the mounted volume erased it."""
    import nltk
    data_dir = os.getenv("NLTK_DATA", "/usr/share/nltk_data")
    os.makedirs(data_dir, exist_ok=True)
    if data_dir not in nltk.data.path:
        nltk.data.path.append(data_dir)
    try:
        nltk.data.find("corpora/wordnet")
    except LookupError:
        # wordnet + omw-1.4 (некоторые версии требуют обе)
        nltk.download("wordnet", download_dir=data_dir, quiet=True, raise_on_error=True)
        nltk.download("omw-1.4", download_dir=data_dir, quiet=True, raise_on_error=True)
        nltk.data.find("corpora/wordnet")

RABBITMQ_USER = os.getenv("RABBITMQ_USER", "guest")
RABBITMQ_PASS = os.getenv("RABBITMQ_PASS", "guest")
RABBITMQ_QUEUE = os.getenv("RABBITMQ_QUEUE", "queue_task")
RABBITMQ_URL = f"amqp://{RABBITMQ_USER}:{RABBITMQ_PASS}@rabbitmq/"

CEFR_MODEL_PATH = os.getenv("CEFR_MODEL_PATH", "artifacts/coral_cefr_model.pkl")

_cefr_model = CoralCEFRModel.load(CEFR_MODEL_PATH)
_feature_extractor = ClassificationFeatureExtractor()
_sentence_selector = SentencePredictionService(
    model=_cefr_model,
    feature_extractor=_feature_extractor,
    batch_size=16,
    sentence_limit=4,
)

_exercise_generator = ExerciseGenerator()

_ensure_wordnet()

async def handle_message(message: IncomingMessage) -> None:
    async with message.process():
        try:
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

                # task started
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
                # task failed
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
            # это ошибки парсинга/инфры
            print(f"[X] Error while handling message: {e}")


async def main() -> None:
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
