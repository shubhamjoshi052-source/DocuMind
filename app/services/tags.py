from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tag import Tag


async def get_or_create_tags(
        db: AsyncSession, user_id: int, names: list[str]
) -> list[Tag]:
    if not names:
        return []

    existing = (
        await db.scalars(
            select(Tag).where(Tag.user_id == user_id, Tag.name.in_(names))
        )
    ).all()
    by_name = {tag.name: tag for tag in existing}

    for name in names:
        if name not in by_name:
            tag = Tag(user_id=user_id, name=name)
            db.add(tag)
            by_name[name] = tag

    await db.flush()  #assigns ids to new tags without committing yet
    return [by_name[name] for name  in names]
