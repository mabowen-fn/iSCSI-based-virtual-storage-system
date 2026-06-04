from fastapi import FastAPI

from api.routes import router


app = FastAPI(
    title="Storage Virtualization"
)

app.include_router(router)