from fastapi import APIRouter
from ...services.health_service import health_live_payload, health_ready_payload

router = APIRouter(tags=["health"])


@router.get("/api/health/live")
async def health_live():
    return health_live_payload()


@router.get("/api/health/ready")
async def health_ready():
    return health_ready_payload()


@router.get("/api/health")
async def health_full():
    return health_ready_payload()
