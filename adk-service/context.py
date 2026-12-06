from dataclasses import dataclass, field
from typing import Any

from config import ACTIVE_CONTEXT_TOKEN_CAP


def _estimate_tokens(text: str) -> int:
    """Lightweight token estimator (~4 chars per token) for context budget tracking."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


@dataclass
class BoundedContextState:
    """Manages offloaded artifacts, rolling summary, and recent window under a 4k cap."""

    rolling_summary: str = ""
    offloaded_items: dict[str, str] = field(default_factory=dict)
    recent_turns: list[dict[str, str]] = field(default_factory=list)

    def _current_tokens(self) -> int:
        summary_tokens = _estimate_tokens(self.rolling_summary)
        turns_tokens = sum(
            _estimate_tokens(t.get("role", "")) + _estimate_tokens(t.get("content", ""))
            for t in self.recent_turns
        )
        return summary_tokens + turns_tokens

    def record_turn(self, role: str, content: str, max_tokens: int = ACTIVE_CONTEXT_TOKEN_CAP) -> None:
        cleaned = content.strip()
        if not cleaned:
            return

        # 1. Context offloading: move oversized single entries to an external store with a stub.
        if _estimate_tokens(cleaned) > 600:
            ref_id = f"offload_{len(self.offloaded_items) + 1}"
            self.offloaded_items[ref_id] = cleaned
            cleaned = f"[Offloaded {ref_id} ({_estimate_tokens(cleaned)} est. tokens): {cleaned[:180]}...]"

        self.recent_turns.append({"role": role, "content": cleaned})
        self._compact_to_budget(max_tokens=max_tokens)

    def _compact_to_budget(self, max_tokens: int) -> None:
        # 2. Rolling summarization + window compaction when active context exceeds budget.
        while self._current_tokens() > max_tokens and len(self.recent_turns) > 2:
            evicted = self.recent_turns.pop(0)
            snippet = f"{evicted['role']}: {evicted['content'][:160]}"
            if self.rolling_summary:
                combined = f"{self.rolling_summary} | {snippet}"
            else:
                combined = snippet

            # Cap rolling summary itself so it never crowds the active window.
            if _estimate_tokens(combined) > 900:
                combined = combined[-3200:]

            self.rolling_summary = combined

        # Hard guard if even rolling_summary + latest turn exceeds budget.
        while self._current_tokens() > max_tokens and self.rolling_summary:
            self.rolling_summary = self.rolling_summary[len(self.rolling_summary) // 2 :].lstrip(" |;")

    def build_bounded_prompt(self, user_prompt: str) -> str:
        sections: list[str] = []
        if self.rolling_summary:
            sections.append(f"[Conversation Summary]\n{self.rolling_summary}")
        if self.offloaded_items:
            keys = ", ".join(sorted(self.offloaded_items.keys())[-5:])
            sections.append(f"[Offloaded Context Keys Available]: {keys}")
        if self.recent_turns:
            history_lines = [f"{t['role'].upper()}: {t['content']}" for t in self.recent_turns[-6:]]
            sections.append("[Recent Turns]\n" + "\n".join(history_lines))

        sections.append(f"[Current User Request]\n{user_prompt}")
        return "\n\n".join(sections)


class ContextManager:
    """Per-session bounded context manager enforcing a 4k active context cap."""

    def __init__(self, active_token_cap: int = ACTIVE_CONTEXT_TOKEN_CAP) -> None:
        self.active_token_cap = active_token_cap
        self._sessions: dict[str, BoundedContextState] = {}

    def get_or_create(self, session_id: str) -> BoundedContextState:
        if session_id not in self._sessions:
            self._sessions[session_id] = BoundedContextState()
        return self._sessions[session_id]

    def prepare_prompt(self, session_id: str, user_prompt: str) -> str:
        state = self.get_or_create(session_id)
        bounded = state.build_bounded_prompt(user_prompt)
        state.record_turn("user", user_prompt, max_tokens=self.active_token_cap)
        return bounded

    def record_response(self, session_id: str, assistant_reply: str) -> dict[str, Any]:
        state = self.get_or_create(session_id)
        state.record_turn("assistant", assistant_reply, max_tokens=self.active_token_cap)
        return {
            "estimated_active_tokens": state._current_tokens(),
            "active_token_cap": self.active_token_cap,
            "offloaded_count": len(state.offloaded_items),
            "has_rolling_summary": bool(state.rolling_summary),
        }
