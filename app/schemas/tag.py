from pydantic import BaseModel


class TagCount(BaseModel):
    name: str
    document_count: int