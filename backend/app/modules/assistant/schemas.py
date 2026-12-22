import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    status: str
    created_at: datetime
    updated_at: datetime


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID | None
    chunk_id: uuid.UUID | None
    document_title: str
    locator: str | None
    page_number: int | None
    sheet_name: str | None
    snippet: str
    score: float


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    abstained: bool
    provider: str | None
    model: str | None
    prompt_tokens: int
    completion_tokens: int
    cost_estimate: float
    latency_ms: int
    created_at: datetime


class MessageWithSources(MessageOut):
    sources: list[SourceOut] = Field(default_factory=list)


class ConversationDetail(BaseModel):
    conversation: ConversationOut
    messages: list[MessageWithSources]


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class ExchangeResponse(BaseModel):
    user_message: MessageOut
    assistant_message: MessageWithSources


class AgentOut(BaseModel):
    key: str
    name: str
    description: str
    tools: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    # Budget total (prompt + complétion) par étape ; 0 = pas d'appel LLM.
    max_tokens: int = 0


class UsageOut(BaseModel):
    period_start: datetime
    period_end: datetime
    calls: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_estimate: float
