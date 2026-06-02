from typing import TypedDict, Literal, Optional


class PMState(TypedDict):
    task_id: str
    task_description: str
    role: Literal["you", "collaborator", "ai_engineer", "ai_analyst", "ai_writer"]
    complexity: Literal["low", "high"]
    context: list[str]
    output: Optional[str]
    status: Literal["pending", "in_progress", "done", "needs_review"]
    history: list[dict]
