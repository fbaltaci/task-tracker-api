from fastapi import FastAPI

from app.routers import health, tasks


app = FastAPI(title="Task Tracker API")
app.include_router(health.router)
app.include_router(tasks.router)
