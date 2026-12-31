from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.sessions import get_db
from app.deps import get_current_user
from app.models.tag import Tag, document_tags
from app.models.user import User
from app.schemas.tag import TagCount

router = APIRouter(prefix="/tags", tags=["tags"])

@router.get("", response_model=list[TagCount])
async def list_tags(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Tag.name, func.count(document_tags.c.document_id))
        .outerjoin(document_tags, document_tags.c.tag_id == Tag.id)
        .where(Tag.user_id == current_user.id)
        .group_by(Tag.id)
        .order_by(Tag.name)
    )
    return [{"name": name, "document_count": count} for name, count in result.all()]