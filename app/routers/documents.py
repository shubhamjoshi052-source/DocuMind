from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.sessions import get_db
from app.deps import get_current_user
from app.models.document import Document
from app.models.tag import Tag
from app.models.user import User
from app.schemas.document import (
    DocumentCreate,
    DocumentPage,
    DocumentRead,
    DocumentUpdate,
)
from app.services.tags import get_or_create_tags

router = APIRouter(prefix="/documents", tags=["documents"])


async def get_owned_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Document:
    document = await db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.user_id == current_user.id,
        )
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def create_document(
    data: DocumentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    tags = await get_or_create_tags(db, current_user.id, data.tags)
    document = Document(
        user_id=current_user.id,
        title=data.title,
        content=data.content,
        tags=tags,
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)
    return document


@router.get("", response_model=DocumentPage)
async def list_documents(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    tag: str | None = Query(default=None, max_length=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    filters = [Document.user_id == current_user.id]
    if tag:
        filters.append(Document.tags.any(Tag.name == tag.strip().lower()))
    
    total = await db.scalar(
        select(func.count())
        .select_from(Document)
        .where(*filters)
    )
    result = await db.scalars(
        select(Document)
        .where(*filters)
        .order_by(Document.created_at.desc(), Document.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return {
        "items": list(result),
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/{document_id}", response_model=DocumentRead)
async def get_document(document: Document = Depends(get_owned_document)):
    return document


@router.patch("/{document_id}", response_model=DocumentRead)
async def update_document(
    data: DocumentUpdate,
    document: Document = Depends(get_owned_document),
    db: AsyncSession = Depends(get_db),
):
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    tag_names = changes.pop("tags", None)

    for field, value in changes.items():
        setattr(document, field, value)
    if tag_names is not None:
        document.tags = await get_or_create_tags(db, document.user_id, tag_names)

    await db.commit()
    await db.refresh(document)
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document: Document = Depends(get_owned_document),
    db: AsyncSession = Depends(get_db),
):
    await db.delete(document)
    await db.commit()