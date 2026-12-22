# Gaia

Eine lokale RAG-Pipeline, die KI-Assistenten als gemeinsames Gedächtnis dient. Notizen und Entscheidungen aus früheren Sitzungen liegen in PostgreSQL, die Modelle laufen lokal über Ollama.

## Wie eine Frage beantwortet wird

```
Frage
 ├─ Embedding (embeddinggemma) ──► ähnliche Einträge, pgvector ──┐
 └─ seltene Wörter ──► deutsche Volltextsuche, tsvector ─────────┤
                                                                 ▼
                                             Reciprocal Rank Fusion, 12 Kandidaten
                                                                 ▼
                                       lokales LLM (qwen3.5:4b) wählt höchstens 5 aus
                                                                 ▼
                                              ganze Einträge an den Assistenten
```

- **Hybrid Search:** Embeddings finden Gemeintes, die Volltextsuche findet Namen und Fachbegriffe, die Vektoren verwischen. Häufige Wörter zählen nicht.
- **Auswahl durch ein LLM:** Hilft keiner der Kandidaten, kommt nichts zurück. Antwortet das Modell zu spät, liefert Gaia die drei besten Treffer und kennzeichnet sie als ungeprüft.
- **Die Antwort selbst** schreibt der Assistent, der gefragt hat. Gaia liefert nur den Kontext.

## Was gegen Halluzinationen hilft

- Das LLM antwortet in einem festen JSON-Schema. Regeln prüfen danach, ob ein Fund wirklich im Originaltext steht.
- Ein neues Muster über den Nutzer braucht Belege aus mindestens 3 Einträgen an 2 verschiedenen Tagen, und es zählt erst nach einer Freigabe durch den Menschen.
- Das Erkennen solcher Muster macht bewusst kein lokales Modell. Im Versuch haben kleine Modelle Beispiele aus der Anweisung wiederholt oder Unzusammenhängendes verbunden.
- Ein Laufprotokoll hält fest, was Gaia von selbst getan hat, mit welchem Modell und warum etwas weggelassen wurde. Es enthält keine Inhalte.

## Private Einträge

Geräte arbeiten mit einer eigenen Datenbankrolle. Row Level Security blendet private Einträge schon in PostgreSQL aus, nicht erst im Programm. Tokens liegen nur als Hash in der Datenbank, und jede Änderung bleibt als Version erhalten.

## Starten

```bash
cp .env.example deploy/.env      # DB_PASSWORD setzen
docker compose -f deploy/compose.yml up -d --build
docker exec iris-ollama ollama pull embeddinggemma:300m
docker exec iris-ollama ollama pull qwen3.5:4b
docker exec gaia python -m src.gaia.app add-device laptop   # zeigt den Token einmal an
```

Gaia gehört in ein privates Netz, etwa Tailscale, und nicht offen ins Internet. Unter WSL2 mit NVIDIA-Karte kommt `-f deploy/compose.wsl.yml` dazu.

## Tests

```bash
uv run pytest
```

Sie prüfen Fusion, Zerlegung und die Regeln, ohne Datenbank und ohne Modelle.

## Aufbau

| Datei | Aufgabe |
|---|---|
| `src/gaia/app.py` | HTTP-Schnittstelle, Abgleich der Geräte, Suche, Index |
| `src/gaia/patterns.py` | Muster erkennen, belegen und freigeben |
| `src/gaia/propose.py` | offene Punkte aus Notizen filtern und gruppieren |
| `src/gaia/runs.py` | Laufprotokoll |
| `src/gaia/calendar.py`, `history.py` | Kalender und Verlauf |
| `src/gaia/schema.sql` | Tabellen, Index, Row Level Security |

Dies ist ein Auszug aus einem privaten Projekt. Der Client (IRIS), der Claude Code und andere Assistenten anbindet, liegt nicht hier. Kommentare im Code verweisen teilweise darauf.
