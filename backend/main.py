"""FastAPI main application - Inventory Audit Management System."""
import os
import logging
import warnings
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

# Suppress SSL warnings (we use verify=False intentionally for the gateway)
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

from services.database import init_db
from services.data_seeder import seed_data
from api.auth import router as auth_router, ensure_default_users
from api.inventory import router as inventory_router
from api.audits import router as audits_router
from api.dashboard import router as dashboard_router
from api.chat import router as chat_router
from api.websocket import router as ws_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """App startup/shutdown lifecycle."""
    logger.info("Starting Inventory Audit Management System...")
    init_db()
    ensure_default_users()
    result = seed_data(num_products=300, force=False)
    logger.info(f"Seed result: {result}")
    yield
    logger.info("Shutting down...")


app = FastAPI(
    title="Inventory Audit Management System",
    description="AI-powered warehouse inventory audit platform for Indian logistics",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow localhost 3000-3002 and 127.0.0.1 variants
origins = [
    "http://localhost:3000", "http://localhost:3001", "http://localhost:3002",
    "http://127.0.0.1:3000", "http://127.0.0.1:3001", "http://127.0.0.1:3002",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "service": "Inventory Audit Management System",
        "status": "running",
        "version": "1.0.0",
        "docs": "/docs",
    }


@app.get("/api/health")
async def health():
    return {"status": "healthy", "service": "inventory-audit-api"}


# Register routers
app.include_router(auth_router)
app.include_router(inventory_router)
app.include_router(audits_router)
app.include_router(dashboard_router)
app.include_router(chat_router)
app.include_router(ws_router)


# Error handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {str(exc)[:200]}"},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
