# sql-rag

Ask questions about a SQL Server database in plain language. sql-rag finds the relevant tables with a vector search (Qdrant + Ollama embeddings), has a local LLM write a read-only T-SQL query, validates it, runs it, and answers. The models run locally through Ollama.

## How it works

```mermaid
flowchart LR
    Q[Question] --> R[Retrieve tables<br/>and business rules]
    R --> G[LLM writes T-SQL]
    G --> V[Validate]
    V --> E[Run on SQL Server]
    E --> A[Answer]
    V -- rejected --> G
    E -- error --> G
```

A rejected or failing query is sent back to the model with the error, for up to 3 attempts.

## Features

- **Guarded queries**: only a single `SELECT` on known `dbo` tables is allowed.
- **Follow-up questions**: remembers the last 3 successful turns ("now only for last month").
- **Large results**: shows 200 rows at a time. Type `next` for the next page, or export everything.
- **Export**: `export excel`, `export csv` or `export pdf` re-runs the query and writes the rows to `exports/`. Excel and CSV stop at 1,000,000 rows (`EXPORT_MAX_ROWS`), PDF at 5,000.
- **Other languages**: non-English questions are translated for table search, the SQL is written against the English schema, and the model is asked to answer in your language.
- **Timings**: every question prints how long each stage took.

## Requirements

- Python 3.10 or later
- [Ollama](https://ollama.com)
- Docker (for Qdrant, and optionally SQL Server)
- Microsoft ODBC Driver 18 for SQL Server

## Setup

```bash
git clone https://github.com/avez07/sql-rag.git
cd sql-rag
pip install -r requirements.txt
cp .env.example .env              # then edit it
docker compose up -d qdrant       # or `docker compose up -d` to also start SQL Server
ollama pull nomic-embed-text
ollama pull qwen2.5-coder:7b
python indexer.py                 # index your schema and business rules
python pipeline.py
```

No sample database is included: point `.env` at your own.

### Describe your schema

`descriptions.yaml` and `notes.yaml` are written for an example e-commerce schema. Replace them with your own before indexing:

- `descriptions.yaml`: a short description of each table, used to find the right ones.
- `notes.yaml`: business rules (how revenue is calculated, which column means what) and the tables each rule involves.

Run `python indexer.py` again after changing either file or your database schema.

## Configuration

Set these in `.env`:

| Variable | Purpose | Example |
|---|---|---|
| `MSSQL_SERVER` | SQL Server host | `localhost` |
| `MSSQL_DATABASE` | Database to query | `your_database` |
| `MSSQL_USER`, `MSSQL_PASSWORD` | SQL login | |
| `OLLAMA_HOST` | Ollama address | `http://127.0.0.1:11434` |
| `LLM_MODEL` | Model that writes SQL and answers | `qwen2.5-coder:7b` |
| `EMBED_MODEL` | Embedding model (768 dimensions) | `nomic-embed-text` |
| `QDRANT_URL` | Qdrant address | `http://127.0.0.1:6333` |
| `COLLECTION_PREFIX` | Qdrant collection prefix | `sqlrag` |
| `PAGE_SIZE` | Rows per page | `200` |
| `EXPORT_DIR`, `EXPORT_MAX_ROWS` | Export folder and row limit | `exports`, `1000000` |
| `BUYMEACOFFEE_USERNAME` | Optional: prints a support link on exit | |

## Commands

| Command | Action |
|---|---|
| `next` | Show the next page of the last result |
| `export excel` / `csv` / `pdf` | Save the last result to a file |
| `reset` | Clear conversation history |
| `exit` | Quit |

## Security

- **Use a read-only database login.** The query validator (`guard.py`) is one layer of defence, and `ApplicationIntent=ReadOnly` does not by itself prevent writes. Avoid using `sa` outside local testing.
- Indexing stores up to 3 sample rows per table in Qdrant and includes them in prompts. Columns whose names look sensitive (password, email, phone, card and similar) are skipped, but the check is by name only.
- The bundled `docker-compose.yml` runs Qdrant without authentication. Do not expose its ports to untrusted networks.

## Tests

```bash
pytest test_guard.py
```

## Limitations

- `nomic-embed-text` is English-centric, which is why non-English questions are translated before search.
- PDF export uses Arial (Windows) or DejaVu (Linux) when available. Scripts those fonts lack, such as Chinese or Japanese, need a different font.
