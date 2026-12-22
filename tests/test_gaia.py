"""Search fusion, chunking and the rules that check what a model says. No database, no models."""

from src.gaia import patterns, propose
from src.gaia.app import fuse, split


def note(key):
    return {"kind": "chat", "key": key, "title": key, "text": "", "date": ""}


def test_an_entry_found_by_both_searches_comes_first():
    by_meaning, by_words = [note("a"), note("b")], [note("b"), note("c")]
    assert [n["key"] for n in fuse(by_meaning, by_words)] == ["b", "a", "c"]


def test_split_keeps_every_word_and_the_size():
    text = " ".join(f"wort{n}" for n in range(900))
    pieces = split(text)
    assert len(pieces) > 1 and all(len(p) <= 1500 for p in pieces)
    assert " ".join(pieces).split() == text.split()


def test_a_pattern_needs_three_entries_on_two_days():
    def shown(*pairs):
        return [{"source": source, "day": day} for source, day in pairs]

    assert patterns.supported(shown(("a", "1"), ("b", "1"), ("c", "2")))
    assert not patterns.supported(shown(("a", "1"), ("b", "2")))  # Two entries
    assert not patterns.supported(shown(("a", "1"), ("b", "1"), ("c", "1")))  # One day
    assert not patterns.supported(shown(("a", "1"), ("a", "2"), ("a", "3")))  # One entry


def test_a_proposal_must_come_from_the_open_section():
    text = "## Ergebnis\nCache einbauen.\n## Offen\nBackup auf neue Platte umziehen.\n"
    assert propose.grounded_in_open({"title": "Backup umziehen"}, text)
    assert not propose.grounded_in_open({"title": "Cache einbauen"}, text)


def test_unusable_model_output_is_dropped():
    assert propose.parse_proposals("kaputt") == []
    assert propose.parse_proposals({"vorschlaege": [{"art": "unbekannt", "titel": "x"}]}) == []
