from fastapi import FastAPI
import logging

from api.routes import router, scheduler

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Storage Virtualization",
    description="Production-capable iSCSI Storage Virtualization Platform"
)

app.include_router(router)


@app.on_event("startup")
async def startup_event():
    logger.info("Starting Storage Virtualization API")
    await scheduler.start()
    logger.info("Scheduler started")


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down Storage Virtualization API")
    await scheduler.stop()
    logger.info("Scheduler stopped")
