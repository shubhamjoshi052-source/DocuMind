from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.sessions import get_db
from app.deps import get_current_user
from app.models.document import Document
from app.models.user import User
from app.schemas.document import DocumentRead, normalize_tags
from app.schemas.wikipedia import WikipediaImport
from app.services.tags import get_or_create_tags
from app.services.wikipedia import (
    AmbiguousTitleError,
    PageNotFoundError,
    UpstreamError,
    UpstreamTimeoutError,
    WikipediaClient,
)

router = APIRouter(prefix="/import", tags=["import"])


def get_wikipedia_client() -> WikipediaClient:
    return WikipediaClient()


@router.post(
    "/wikipedia", response_model=DocumentRead, status_code=status.HTTP_201_CREATED
)
async def import_from_wikipedia(
    data: WikipediaImport,
    current_user: User = Depends(get_current_user),
    wiki: WikipediaClient = Depends(get_wikipedia_client),
    db: AsyncSession = Depends(get_db),
):
    try:
        summary = await wiki.fetch_summary(data.title)
    except PageNotFoundError:
        raise HTTPException(status_code=404, detail="Wikipedia page not found")
    except AmbiguousTitleError:
        raise HTTPException(
            status_code=422,
            detail="That title is ambiguous; try a more specific one",
        )
    except UpstreamTimeoutError:
        raise HTTPException(
            status_code=504, detail="Wikipedia took too long to respond"
        )
    except UpstreamError:
        raise HTTPException(
            status_code=502, detail="Wikipedia is unavailable right now"
        )

    content = summary.extract
    if summary.url:
        content = f"{content}\n\nSource: {summary.url}"

    tag_names = normalize_tags(["wikipedia", *data.tags])
    tags = await get_or_create_tags(db, current_user.id, tag_names)

    document = Document(
        user_id=current_user.id,
        title=summary.title[:200],
        content=content,
        tags=tags,
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)
    return document