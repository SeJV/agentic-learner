import json as _json
from pydantic import BaseModel, Field, field_validator


def _parse_json_list(v: str) -> list:
    v = v.strip()
    if not v:
        return []
    return _json.loads(v)


class LearnInput(BaseModel):
    topic: str = Field(description="Knowledge page name, e.g. PythonPatterns, AlgorithmNotes")
    information: str = Field(description="Factual information about the topic (markdown)")
    description: str = Field(default="", description="One-sentence summary of what this page covers")
    covers: list[str] = Field(default=[], description='File paths or globs as JSON array')

    @field_validator("covers", mode="before")
    @classmethod
    def deserialize_covers(cls, v):
        if isinstance(v, str):
            return _parse_json_list(v)
        return v


class ChapterInput(BaseModel):
    topic: str = Field(description="Knowledge page name")
    chapter_title: str = Field(description="Chapter heading (without ## prefix)")
    content: str = Field(default="", description="Chapter body content (markdown)")


class RecallInput(BaseModel):
    topic: str = Field(description="Knowledge page name")


class SearchKnowledgeInput(BaseModel):
    query: str = Field(description="Search query string")
