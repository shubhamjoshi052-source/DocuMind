from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.sessions import get_db
from app.routers import auth, documents, imports, tags

app = FastAPI(title="DocuMind")

app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(tags.router)
app.include_router(imports.router)

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/health/db")
async def health_db(db: AsyncSession = Depends(get_db)):
    result = await db.execute(text("SELECT 1"))
    return {"database": "ok", "result": result.scalar()}