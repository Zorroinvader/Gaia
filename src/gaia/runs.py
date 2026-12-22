"""
Run Log
=======

What Gaia did by itself, step by step: which entry, with which model, how long
it took, what came of it and why something was left out. access_log says what
the devices asked for; this says what happened in between.

Only keys and reasons, never contents: the log outlives private or forgotten
entries. Devices cannot read it.

Steps:
  index    an entry became searchable (detail: pieces)
  scan     a chat was read (detail: knowledge, proposals, reasons, asked)
  expire   an open proposal of an old chat left the inbox
  group    proposals got their Oberkategorie (detail: items, changed)
"""

from __future__ import annotations

import time

KEEP_DAYS = 90
MAX_ERROR = 300

# Why a chat gave no proposal, or one of them was left out
OLD_CHAT = "old_chat"
NOTHING_OPEN = "nothing_open"
MODEL_FOUND_NOTHING = "model_found_nothing"
NOT_FROM_OPEN = "not_from_open"
UNCLEAR = "unclear"
NOT_HIS = "neither_his_nor_a_plan"
DUPLICATE = "duplicate"
OVER_LIMIT = "over_limit"
DECIDED = "already_decided"


def since(start: float) -> int:
    """Milliseconds since time.monotonic() gave `start`."""
    return round((time.monotonic() - start) * 1000)


async def record(
    connection, step: str, *, kind: str = "", key: str = "", seq: int | None = None,
    model: str = "", ms: int | None = None, error: BaseException | None = None, **detail,
) -> None:
    """Write one step. With an error it counts as failed."""
    if error is not None:
        detail["error"] = (str(error) or repr(error))[:MAX_ERROR]
    await connection.execute(
        "INSERT INTO run_log (step, kind, key, seq, model, ms, ok, detail) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)",
        step, kind, key, seq, model, ms, error is None, detail,
    )


async def forget_old(connection) -> None:
    await connection.execute("DELETE FROM run_log WHERE at < now() - make_interval(days => $1)", KEEP_DAYS)
