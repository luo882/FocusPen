"""极简撤销栈：只存文本快照，够用且绝不出错。"""
from __future__ import annotations


class UndoStack:
    def __init__(self, limit: int = 400):
        self.limit = limit
        self._undo: list[tuple[str, int]] = []
        self._redo: list[tuple[str, int]] = []

    def push(self, text: str, caret: int) -> None:
        if self._undo and self._undo[-1] == (text, caret):
            return
        self._undo.append((text, caret))
        if len(self._undo) > self.limit:
            del self._undo[0 : len(self._undo) - self.limit]
        self._redo.clear()

    def undo(self, current_text: str, current_caret: int) -> tuple[str, int] | None:
        if not self._undo:
            return None
        state = self._undo.pop()
        self._redo.append((current_text, current_caret))
        return state

    def redo(self, current_text: str, current_caret: int) -> tuple[str, int] | None:
        if not self._redo:
            return None
        state = self._redo.pop()
        self._undo.append((current_text, current_caret))
        return state

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)
