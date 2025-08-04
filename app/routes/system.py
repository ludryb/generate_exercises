import logging
from fastapi import APIRouter


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

router = APIRouter()


@router.get("/system/health")
def health():
    return {"status service": "ok"}
@router.post('/system/init')
def init_db():
    from database.database import init_db
    print(init_db())