"""
Apple Calendar
==============

The Mac reads the iPhone calendar and hands Gaia the current snapshot.
Theia Planer shows those events as Termine. A chat appointment that is
already in the calendar stays out of the inbox, so it is not asked twice.
Exact titles Arbeit, Homeoffice and Schule stay in the calendar as blockers
and are not Termine. A differently named appointment, such as Schule
Jahresbericht, still counts.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date

DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
MAX_EVENTS = 400
MAX_TITLE = 120
MAX_TEXT = 400
KIND = "termin"
# Exact titles only: a real appointment may still mention Schule or Arbeit.
BLOCKER = {"arbeit", "homeoffice", "schule"}


def blocker(title: str) -> bool:
    """Whether this calendar title is only a time block, not an appointment."""
    return " ".join((title or "").split()).casefold() in BLOCKER


def fold(title: str) -> str:
    """Letters and digits only, so 'Beispielband Konzert' meets 'Beispielband-Konzert in Köln'."""
    return re.sub(r"[^a-z0-9äöüß]+", "", (title or "").casefold())


def same(left: dict, right: dict) -> bool:
    """Same day and a title that names the same appointment."""
    if (left.get("start") or "") != (right.get("start") or ""):
        return False
    a, b = fold(left.get("title") or ""), fold(right.get("title") or "")
    if len(a) < 4 or len(b) < 4:
        return a == b and bool(a)
    return a == b or a in b or b in a


def check_event(event) -> dict:
    """One calendar event Theia may store. Raises ValueError if it cannot be used."""
    if not isinstance(event, dict):
        raise ValueError("event")
    title = " ".join(str(event.get("title") or "").split())
    start, end = str(event.get("start") or ""), str(event.get("end") or "") or str(event.get("start") or "")
    ident = str(event.get("id") or "").strip()
    if not title or blocker(title) or not DAY.fullmatch(start) or not DAY.fullmatch(end) or end < start:
        raise ValueError("event")
    if not ident:
        ident = hashlib.sha256(f"{title}\n{start}\n{end}".encode()).hexdigest()[:16]
    key = ident if re.fullmatch(r"[\w.-]{1,100}", ident) else hashlib.sha256(ident.encode()).hexdigest()[:24]
    text = " ".join(str(event.get("text") or event.get("location") or "").split())
    return {
        "key": f"cal.{key}"[:100],
        "title": title[:MAX_TITLE],
        "start": start,
        "end": end,
        "text": text[:MAX_TEXT],
        "calendar": " ".join(str(event.get("calendar") or "").split())[:80],
    }


def item(key: str, data: dict) -> dict:
    """What Theia shows for one calendar event."""
    start, end = data.get("start") or "", data.get("end") or data.get("start") or ""
    text = data.get("text") or data.get("calendar") or ""
    return {
        "id": key,
        "from": "Termin · Kalender",
        "title": data.get("title") or "",
        "action": "Im Kalender",
        "kind": "termin",
        "start": start,
        "end": end,
        "text": text,
        "chat_id": "",
        "vorhaben": data.get("vorhaben") or "",
    }


def upcoming(data: dict, today: date | None = None) -> bool:
    """Still running or still ahead. A trip that started yesterday stays visible."""
    today = (today or date.today()).isoformat()
    end = data.get("end") or data.get("start") or ""
    return bool(end) and end >= today


def hides(proposal: dict, events: list[dict]) -> bool:
    """A chat Termin that is already in the calendar does not need a second yes."""
    if proposal.get("kind") not in ("termin", "kalender"):
        return False
    return any(same(proposal, event) for event in events)


def merge(events: list[dict], accepted: list[dict]) -> list[dict]:
    """Calendar first, then accepted chat items that the calendar does not already have."""
    kept = [item for item in accepted if not hides(item, events)]
    dates = sorted(events, key=lambda entry: (entry.get("start") or "", entry.get("title") or ""))
    return [*dates, *kept]


async def replace(connection, device: str, events: list[dict]) -> int:
    """Replace the stored calendar with this snapshot. Returns how many events remain."""
    checked = []
    for event in events:
        try:
            checked.append(check_event(event))
        except ValueError:
            continue  # Ein kaputter Eintrag darf den übrigen Kalender nicht aufhalten.
    wanted = {entry["key"] for entry in checked}
    old = await connection.fetch("SELECT key, data FROM record WHERE kind = $1", KIND)
    for row in old:
        if row["key"] not in wanted:
            await connection.execute("DELETE FROM record WHERE kind = $1 AND key = $2", KIND, row["key"])
    stored = 0
    for entry in checked:
        data = {k: entry[k] for k in ("title", "start", "end", "text", "calendar")}
        current = next((row["data"] for row in old if row["key"] == entry["key"]), None)
        if current == data:
            stored += 1
            continue
        seq = await connection.fetchval("SELECT nextval('change_seq')")
        await connection.execute(
            "INSERT INTO record (kind, key, data, seq, device) VALUES ($1, $2, $3, $4, $5) "
            "ON CONFLICT (kind, key) DO UPDATE SET data = $3, seq = $4, device = $5, changed_at = now()",
            KIND, entry["key"], data, seq, device,
        )
        await connection.execute(
            "INSERT INTO record_version (seq, kind, key, data, device) VALUES ($1, $2, $3, $4, $5)",
            seq, KIND, entry["key"], data, device,
        )
        stored += 1
    return stored


async def list_upcoming(connection, today: date | None = None) -> list[dict]:
    """Calendar events that have not ended, soonest first."""
    rows = await connection.fetch("SELECT key, data FROM record WHERE kind = $1", KIND)
    found = [
        item(row["key"], row["data"])
        for row in rows
        if upcoming(row["data"], today) and not blocker(row["data"].get("title") or "")
    ]
    found.sort(key=lambda entry: (entry.get("start") or "", entry.get("title") or ""))
    return found
