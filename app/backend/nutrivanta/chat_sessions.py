"""Thread-safe in-memory session store for context-aware follow-up resolution."""
from __future__ import annotations

import threading
from collections import deque


class SessionStore:
    def __init__(self, max_turns: int = 10) -> None:
        self._lock = threading.Lock()
        self._max_turns = max_turns
        self._sessions: dict[str, deque[tuple[str, str]]] = {}

    def last_question(self, session_id: str | None) -> str | None:
        if not session_id:
            return None
        with self._lock:
            q = self._sessions.get(session_id)
            return q[-1][0] if q else None

    def history(self, session_id: str | None) -> list[tuple[str, str]]:
        if not session_id:
            return []
        with self._lock:
            return list(self._sessions.get(session_id) or [])

    def append(self, session_id: str | None, question: str, answer_summary: str = "") -> None:
        if not session_id or not question.strip():
            return
        with self._lock:
            q = self._sessions.setdefault(session_id, deque(maxlen=self._max_turns))
            q.append((question.strip(), answer_summary.strip()))

    def reset(self, session_id: str | None) -> None:
        if not session_id:
            return
        with self._lock:
            self._sessions.pop(session_id, None)
