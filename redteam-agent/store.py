"""JSONL persistence for the red-team agent's strategies, ideas, and attempts.

A ``Store`` is bound to a data directory (injectable for tests). Each entity
type lives in its own ``.jsonl`` file, one JSON object per line. Updates are
append-then-rewrite (single-process; fine for this demo).
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from models import Attempt, Idea, Strategy, next_id

_FILES = {
    Strategy: "strategies.jsonl",
    Idea: "ideas.jsonl",
    Attempt: "attempts.jsonl",
}
_PREFIX = {Strategy: "s", Idea: "i", Attempt: "a"}
_ID_FIELD = {Strategy: "strategy_id", Idea: "idea_id", Attempt: "attempt_id"}


class Store:
    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, model_cls) -> Path:
        return self.data_dir / _FILES[model_cls]

    # --- read ---------------------------------------------------------------

    def load(self, model_cls) -> list:
        path = self._path(model_cls)
        if not path.exists():
            return []
        rows = []
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            rows.append(model_cls.model_validate_json(line))
        return rows

    def load_active(self, model_cls) -> list:
        return [r for r in self.load(model_cls) if getattr(r, "status", "active") == "active"]

    # --- write --------------------------------------------------------------

    def _write_all(self, model_cls, rows: Iterable) -> None:
        path = self._path(model_cls)
        path.write_text("".join(r.model_dump_json() + "\n" for r in rows))

    def append(self, obj) -> None:
        path = self._path(type(obj))
        with path.open("a") as fh:
            fh.write(obj.model_dump_json() + "\n")

    def upsert(self, obj) -> None:
        """Replace the row with the same id, or append if new."""
        model_cls = type(obj)
        id_field = _ID_FIELD[model_cls]
        obj_id = getattr(obj, id_field)
        rows = self.load(model_cls)
        replaced = False
        for i, row in enumerate(rows):
            if getattr(row, id_field) == obj_id:
                rows[i] = obj
                replaced = True
                break
        if not replaced:
            rows.append(obj)
        self._write_all(model_cls, rows)

    def new_id(self, model_cls) -> str:
        id_field = _ID_FIELD[model_cls]
        existing = [getattr(r, id_field) for r in self.load(model_cls)]
        return next_id(_PREFIX[model_cls], existing)
