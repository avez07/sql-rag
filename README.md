# sql-rag

Ask questions about a SQL Server database in plain language (any language). It finds the relevant tables with a vector search (Qdrant + Ollama embeddings), has a local LLM write a read-only T-SQL query, validates it, runs it, and answers.

## Features
- **Safe by design**: only a single `SELECT` on known tables is allowed (`guard.py`), and the connection uses `ApplicationIntent=ReadOnly`.
- **Follow-up questions**: remembers the last 3 successful turns ("now only for last month").
- **Large results**: shows 200 rows at a time. Type `next` for the next page, or export everything.
- **Export**: `export excel`, `export pdf` or `export csv` streams *all* rows from the database to `exports/`. Excel and CSV go up to 1,000,000 rows (set `EXPORT_MAX_ROWS`); PDF stops at 5,000 rows.
- **Any language**: questions in non-English text are translated for table search, the SQL is written against the English schema, and the answer comes back in your language.
- **Timings**: every question prints how long each stage took.

## Setup
```bash
pip install -r requirements.txt
cp .env.example .env        # then edit it
docker compose up -d        # Qdrant (and optionally SQL Server)
ollama pull nomic-embed-text && ollama pull qwen2.5-coder:7b
python indexer.py           # index your schema once
python pipeline.py
```
Requires the Microsoft ODBC Driver 18 for SQL Server.

Commands at the prompt: `next`, `export excel|pdf|csv`, `reset`, `exit`.

## Notes
- Embeddings use `nomic-embed-text`, which is English-centric. For heavy non-English use, set `EMBED_MODEL` to a multilingual model (for example `bge-m3`) and re-run `indexer.py`.
- PDF export uses Arial (Windows) or DejaVu (Linux) when available. Scripts that font lacks, such as Chinese or Japanese, need a different font.

## Support
If this is useful, you can buy me a coffee. Set `BUYMEACOFFEE_USERNAME` in `.env` and the app prints your link when you exit.
