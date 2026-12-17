"""Transport-neutral async boundary. No upstream credentials or endpoint assumptions."""
from dataclasses import dataclass
from enum import StrEnum
from typing import AsyncIterator, Protocol


class TaskStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    NEEDS_INPUT = "needs_input"
    UNKNOWN = "unknown"


class ProviderError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class TaskRequest:
    prompt: str
    output_types: tuple[str, ...] = ("text",)
    conversation_id: str | None = None
    model: str | None = None
    idempotency_key: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.prompt, str) or not self.prompt.strip():
            raise ProviderError("INVALID_REQUEST", "Prompt must not be empty")
        if not self.output_types or any(not isinstance(x, str) for x in self.output_types):
            raise ProviderError("INVALID_REQUEST", "Output types must be nonempty strings")
        if len(set(self.output_types)) != len(self.output_types):
            raise ProviderError("INVALID_REQUEST", "Duplicate output types")
        if self.idempotency_key is not None and not self.idempotency_key.strip():
            raise ProviderError("INVALID_REQUEST", "Empty idempotency key")


@dataclass(frozen=True, slots=True)
class Artifact:
    id: str
    filename: str
    mime_type: str
    size: int
    sha256: str


@dataclass(frozen=True, slots=True)
class Event:
    seq: int
    kind: str
    text: str | None = None
    status: TaskStatus | None = None
    artifact: Artifact | None = None


@dataclass(frozen=True, slots=True)
class Task:
    id: str
    conversation_id: str
    status: TaskStatus


class Provider(Protocol):
    async def check(self) -> bool: ...
    async def capabilities(self) -> frozenset[str]: ...
    async def submit(self, request: TaskRequest) -> Task: ...
    async def get_task(self, task_id: str) -> Task: ...
    def events(self, task_id: str, after: int = 0) -> AsyncIterator[Event]: ...
    async def artifacts(self, task_id: str) -> tuple[Artifact, ...]: ...
    async def download(self, task_id: str, artifact_id: str) -> bytes: ...
