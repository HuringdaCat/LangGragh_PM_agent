# chromadb_client.py
import os
os.environ["ANONYMIZED_TELEMETRY"] = "False"

# posthog 7.x broke chromadb 0.5.x's 3-arg posthog.capture() call.
# Neutralize it before chromadb imports posthog so no "Failed to send
# telemetry" noise appears.
import posthog as _posthog
_posthog.capture = lambda *_: None  # type: ignore[attr-defined]

import chromadb
from chromadb.config import Settings

_client = chromadb.PersistentClient(
    path=".chromadb",
    settings=Settings(anonymized_telemetry=False),
)
_collection = _client.get_or_create_collection("pm_memory")


def store_context(task_id: str, text: str, metadata: dict | None = None) -> None:
    _collection.upsert(
        ids=[task_id],
        documents=[text],
        metadatas=[metadata] if metadata else None,  # chromadb 0.5.23 rejects empty dicts
    )


def retrieve_context(query: str, n: int = 5) -> list[str]:
    count = _collection.count()
    if count == 0:
        return []
    results = _collection.query(query_texts=[query], n_results=min(n, count))
    docs: list[list[str]] = results.get("documents") or [[]]
    return docs[0]
