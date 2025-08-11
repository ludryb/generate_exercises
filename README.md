<h1 align="center">🚀 Exercise Generator</h1>

<p align="center">
Веб-сервис для генерации упражнений с поддержкой Telegram-бота, регистрации, баланса и панели администратора.
</p>

# Описание

Exercise Generator — это REST API веб-приложение с интеграцией Telegram-бота, позволяющее пользователям регистрироваться, пополнять баланс, просматривать историю транзакций и генерировать упражнения. Для администраторов реализована отдельная панель для управления пользователями и транзакциями.

# Функционал

- **Регистрация и аутентификация пользователей**
- **Пополнение баланса**
- **Просмотр истории транзакций**
- **Генерация упражнений**
- **Интеграция с Telegram-ботом** для быстрого доступа к функционалу сервиса
- **Панель администратора** для пополнения баланса пользователей и просмотра транзакций

# Технологии

- Python
- FastAPI
- PostgreSQL
- RabbitMQ
- Docker
- Telegram Bot API

# Установка и запуск

1. **Клонировать репозиторий**
   ```sh
   git clone https://git.lab.karpov.courses/ljudmila-rybalko-mrw6364/ml_service.git
   cd gen_ex
   ```
2. **Создать файл `.env`** с переменными окружения (см. раздел ниже).

3. **Запуск в Docker**
   ```sh
   docker compose up --build
   ```
   - API: [http://localhost:8000/docs](http://localhost:8000/docs)
   - Личный кабинет: [http://localhost:8000](http://localhost:8000)

4. **Запуск локально**
   (Опционально, инструкции по локальному запуску зависят от вашей среды и не приведены здесь.)

# Переменные окружения

Создайте файл `.env` в корне проекта со следующими переменными:

```env
POSTGRES_PASSWORD=        # Пароль для подключения к PostgreSQL
POSTGRES_DB=              # Название базы данных PostgreSQL
POSTGRES_USER=            # Имя пользователя PostgreSQL
POSTGRES_PORT=            # Порт PostgreSQL (обычно 5432)
POSTGRES_HOST=database_pg # Имя хоста для базы данных (по умолчанию 'database_pg' для Docker)
RABBITMQ_USER=            # Имя пользователя для RabbitMQ
RABBITMQ_PASS=            # Пароль для RabbitMQ
RABBITMQ_QUEUE=generate_tasks # Название очереди RabbitMQ для задач генерации упражнений
TELEGRAM_BOT_TOKEN=       # Токен вашего Telegram-бота
TELEGRAM_BOT_API=         # URL для Telegram Bot API (если используется кастомный эндпоинт)
SECRET_TOKEN_KEY=         # Секретный ключ для подписи токенов доступа
```
