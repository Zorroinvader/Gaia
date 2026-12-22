# Gaia

A local RAG pipeline that gives AI assistants a shared memory. Notes and decisions from earlier sessions are stored in PostgreSQL and found again through hybrid search. All models run locally with Ollama.

Gaia is the backend of a system with three parts. IRIS connects AI assistants to it through MCP, and [Theia](https://github.com/Zorroinvader/Theia-Launcher) is the interface on Mac and iPhone.

## Architecture

```mermaid
flowchart TB
    IRIS["IRIS<br/>MCP server on every device"]
    THEIA["Theia<br/>launcher, inbox, planner"]

    subgraph server["Gaia on a home server, Docker Compose"]
        API["HTTP API, Starlette<br/>one token per device"]
        SEARCH["Hybrid search<br/>vectors, full text, rank fusion"]
        subgraph jobs["Background jobs"]
            INDEX["Index<br/>split and embed entries"]
            PROPOSE["Proposals<br/>find and group open items"]
            LEARN["Patterns<br/>collect and check evidence"]
        end
        DB[("PostgreSQL + pgvector<br/>entries, versions, index, run log<br/>row-level security")]
        OLLAMA["Ollama<br/>embeddinggemma, qwen3.5:4b"]
    end

    IRIS <-->|"sync, search, history, learning"| API
    THEIA <-->|"inbox, planner, calendar"| API
    API --> SEARCH
    API --> DB
    SEARCH --> DB
    SEARCH --> OLLAMA
    INDEX & PROPOSE --> OLLAMA
    INDEX & PROPOSE & LEARN --> DB
```

The search only sees what the asking device may see. The local models never decide alone: rules check their output, and the user approves suggestions in Theia.

## How a question is answered

```mermaid
flowchart TD
    Q[Question] --> E["Embedding<br/>embeddinggemma"]
    Q --> W["Rare words"]
    E --> V["Similar entries<br/>pgvector"]
    W --> T["German full-text search<br/>tsvector"]
    V --> F["Reciprocal Rank Fusion<br/>12 candidates"]
    T --> F
    F --> L["Local LLM picks at most 5<br/>qwen3.5:4b"]
    L --> A["Full entries go to the assistant"]
```

- **Hybrid search:** Embeddings find what is meant. Full-text search finds names and technical terms that vectors blur. Common words do not count.
- **Selection by an LLM:** If none of the candidates helps, nothing is returned. If the model is too slow, Gaia returns the three best matches and marks them as unchecked.
- **The answer** is written by the assistant that asked. Gaia only provides the context.

## Guarding against hallucinations

- The LLM answers in a fixed JSON schema. Rules then check whether a finding really appears in the source text.
- A new pattern about the user needs evidence from at least 3 entries on 2 different days, and it only counts after a human has approved it.
- Finding such patterns is deliberately not left to a small local model. In tests, small models repeated examples from the prompt or connected unrelated things.
- A run log records what Gaia did on its own, with which model, and why something was left out. It contains no content.

## Privacy

Devices use their own database role. Row-level security hides private entries inside PostgreSQL, not just in the application. Tokens are stored only as hashes, and every change is kept as a version.

## Getting started

Requires [Docker](https://www.docker.com).

```bash
git clone https://github.com/Zorroinvader/Gaia.git && cd Gaia
cp .env.example deploy/.env      # set DB_PASSWORD
docker compose -f deploy/compose.yml up -d --build
docker exec iris-ollama ollama pull embeddinggemma:300m
docker exec iris-ollama ollama pull qwen3.5:4b
docker exec gaia python -m src.gaia.app add-device laptop   # prints the token once
```

Run Gaia in a private network such as Tailscale, never openly on the internet. On WSL2 with an NVIDIA card, add `-f deploy/compose.wsl.yml`.

## Tests

```bash
uv run pytest
```

The tests cover rank fusion, chunking and the checking rules. They need neither a database nor models.

## Project structure

| File | Purpose |
|---|---|
| `src/gaia/app.py` | HTTP API, device sync, search and indexing |
| `src/gaia/patterns.py` | Find, support and approve patterns |
| `src/gaia/propose.py` | Filter and group open items from notes |
| `src/gaia/runs.py` | Run log |
| `src/gaia/calendar.py`, `history.py` | Calendar and history |
| `src/gaia/schema.sql` | Tables, indexes and row-level security |

## Status

Gaia is an excerpt from a private project. The client that connects Claude Code and other assistants (IRIS) is not included, and some code comments refer to it. Prompts and filter rules are written for German notes.

## License

No license has been chosen yet. You are welcome to read the code; please ask before reusing it.
