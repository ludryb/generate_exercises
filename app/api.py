from fastapi import FastAPI
from routes import admin, auth, exercises, html, system, telegram, user 

app = FastAPI()

app.include_router(admin.router)
app.include_router(auth.router)
app.include_router(exercises.router)
app.include_router(html.router)
app.include_router(system.router)
app.include_router(telegram.router)
app.include_router(user.router)

