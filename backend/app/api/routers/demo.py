import asyncio

from fastapi import APIRouter, Request

from app.core.errors import NotFound
from app.services.demo_seed import DemoSeeder

router = APIRouter(prefix="/demo", tags=["demo"])
_lock = asyncio.Lock()


@router.post("/seed")
async def seed(request: Request) -> dict[str, int]:
    state = request.app.state
    if not state.settings.demo_seed_enabled or state.settings.environment == "production":
        raise NotFound()
    async with _lock:
        return await DemoSeeder(state.settings, state.db, state.http).run()
