from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

def normalize_tags(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    for value in values:
        name = value.strip().lower()
        if not name:
            raise ValueError("Tag names cannot be empty")
        if len(name) > 50:
            raise ValueError("Tag names must be 50 characters or fewer")
        if name not in cleaned:
            cleaned.append(name)
    return cleaned


class DocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str]) -> list[str]:
        return normalize_tags(value)


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1)
    tags: list[str] | None = Field(default = None, max_length=10)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else normalize_tags(value)


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    summary: str | None
    tags: list[str]
    created_at: datetime
    updated_at: datetime

    @field_validator("tags", mode="before")
    @classmethod
    def tag_objects_to_names(cls, value: Any) -> list[str]:
        return sorted(getattr(tag, "name", tag) for tag in value)


class DocumentPage(BaseModel):
    items: list[DocumentRead]
    total: int
    limit: int
    offset: int
    