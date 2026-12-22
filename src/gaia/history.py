"""
History
=======

What happened when, derived from the stored entries. Nothing is written down a
second time, so the history cannot say anything else than the entries do.
Used by Gaia for all devices and by a device on its own when it is offline.

An event: {"at", "kind", "project", "text", "why", "id", "replaced_by", "recorded"}.
"at" is a time in UTC, or only a day where the time is not known. "recorded" is
when IRIS heard of it, if that was later.
"""

import re

KINDS = ("update", "summary", "chat", "activity")
DECIDED = re.compile(r"^## Entschieden und warum[ \t]*\n(.*?)(?=^## |\Z)", re.M | re.S)
MAX_TEXT = 300


def shorten(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT].rsplit(" ", 1)[0] + " …"


def build(entries: list[tuple[str, dict]]) -> list[dict]:
    """Events from entries (kind, data), oldest first."""
    updates = [data for kind, data in entries if kind == "update"]
    replaced = {data["replaces"]: data for data in updates if data.get("replaces")}
    events = []

    def add(at: str, kind: str, project: str, text: str, why: str = "", **more) -> None:
        events.append({"at": at, "kind": kind, "project": project, "text": text, "why": why,
                       **{name: value for name, value in more.items() if value}})

    for kind, data in entries:
        if kind == "update":
            newer = replaced.get(data.get("id"))
            happened = data.get("happened")
            add(happened or data["timestamp"], data["update_type"], data["project"], data["update"],
                data.get("context") or "", id=data.get("id"), replaced_by=newer and newer["update"],
                recorded=happened and data["timestamp"])
            if data.get("resolved_at"):
                add(data["resolved_at"], "done", data["project"], data["update"])
        elif kind == "summary":
            general = data["kind"] == "general"
            add(data["updated_at"], "topic" if general else "state", "" if general else data["title"],
                f"{data['title']}: {shorten(data['summary'])}" if general else shorten(data["summary"]))
        elif kind == "chat":
            found = DECIDED.search(data["text"])
            decided = found.group(1).strip() if found else ""
            add(data["date"], "chat", data.get("project") or "", data["title"],
                "" if re.match(r"nichts\b", decided, re.I) else shorten(decided), recorded=data.get("recorded"))
        elif kind == "activity":
            for session in data["sessions"]:
                if session.get("ended_at") and session.get("commits"):
                    add(session["ended_at"], "commits", data["project"], "; ".join(reversed(session["commits"])))
    # A day without a time goes before the times of that day, in the order IRIS heard of it
    return sorted(events, key=lambda event: (event["at"], event.get("recorded", "")))


def select(events: list[dict], project: str | None, first: str | None, last: str | None) -> list[dict]:
    """Events of a project between two days (both included, as in "at")."""
    return [
        event for event in events
        if (not project or event["project"].casefold() == project.casefold())
        and (not first or event["at"][:10] >= first) and (not last or event["at"][:10] <= last)
    ]
