import asyncio
import json
import os

from aio_pika import connect_robust, IncomingMessage

from sqlmodel import Session
from database.database import get_engine
from service.business import Client
from models.models import BaseUser


RABBITMQ_USER = os.getenv('RABBITMQ_USER', 'guest')
RABBITMQ_PASS = os.getenv('RABBITMQ_PASS', 'guest')
RABBITMQ_URL = f"amqp://{RABBITMQ_USER}:{RABBITMQ_PASS}@rabbitmq/"

async def handle_message(message: IncomingMessage):
    async with message.process():
        print(f"[*] Received message: {message}")
        try:
            data = json.loads(message.body.decode())
            print(f"[>>] Parsed data True")

            user_id = data['user_id']
            
            input_text = data['input']
            task_id = data['task_id']
            print(f"[>>] user_id={user_id}, task_id={task_id}")
            session = Session(get_engine())
            try:
                user = session.get(BaseUser, user_id)
                if not user:
                    print(f"[!] User {user_id} not found")
                    return
                client = Client(user)
                client.get_exercises(input_text, session, task_id)
                print(f"[+] Exercises generated for user {user_id}")
                session.commit()
            except Exception as e:
                session.rollback()
                print(f"[X] Error while generating exercises: {e}")
                import traceback
                traceback.print_exc()
                raise
            finally:
                session.close()
        except Exception as e:
            print(f"[X] Error while handling message: {e}")
            import traceback
            traceback.print_exc()


async def main():
    print("[*]consumer.py STARTED")
    connection = await connect_robust(RABBITMQ_URL)
    print('[*] Connected to RabbitMQ')
    channel = await connection.channel()
    print('[*] Channel created')
    queue = await channel.declare_queue('generate_tasks', durable=True, auto_delete=False)
    await queue.consume(handle_message, no_ack=False)
    print('[^^] Worker is running...')
    await asyncio.Future()

if __name__ == '__main__':
    asyncio.run(main())
