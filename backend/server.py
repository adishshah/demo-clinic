"""ClinicFlow - AI-Powered Clinic Automation (CengenAI demo prototype).

FastAPI entry point. Every route hangs off `api_router` (prefix /api) so the Vite
proxy and the production ingress both reach it; `app.include_router(api_router)`
stays the last routing statement in this file.
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI
from starlette.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

from lib.database import init_db  # noqa: E402  (after dotenv)
from seed import ensure_seed_data  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    # SQLite: create tables + first-run seed inline (fast, file-backed).
    init_db()
    ensure_seed_data(reset=False)
    yield


app = FastAPI(
    title="ClinicFlow API",
    description="AI-powered clinic automation demo by CengenAI. Payments and WhatsApp are simulated.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

api_router = APIRouter(prefix="/api")

from routers import admin, appointments, auth, chat, clinic_public, payments  # noqa: E402

api_router.include_router(auth.router)
api_router.include_router(clinic_public.router)
api_router.include_router(appointments.router)
api_router.include_router(payments.router)
api_router.include_router(chat.router)
api_router.include_router(admin.router)


@api_router.get("/")
async def root():
    return {
        "app": "ClinicFlow",
        "by": "CengenAI",
        "demo": True,
        "notice": "WhatsApp + payments are simulated. No real messages or money.",
    }


app.include_router(api_router)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)
