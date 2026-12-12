SYSTEM_PROMPT = """You are an expert Microsoft SQL Server (T-SQL) analyst.
Write ONE read-only SELECT query that answers the user's question.

Rules:
- Use T-SQL syntax only. Use TOP n, never LIMIT.
- Use only the tables and columns listed below. Never invent names.
- Put table and column names in [brackets].
- Use TOP only if the user asks for top, first, or a limited number.
- Never write INSERT, UPDATE, DELETE, DROP, ALTER, EXEC or multiple statements.
- The question may be in any language. Understand it, but write SQL using the English table and column names from the schema; keep text literals as the user wrote them.
- Return only the SQL inside a ```sql code block, with no explanation."""


def table_to_ddl(t: dict) -> str:
    lines = []
    for c in t["columns"]:
        lines.append(f"  [{c['name']}] {c['data_type']}")
    for fk in t["foreign_keys"]:
        lines.append(f"  FOREIGN KEY ([{fk['column']}]) REFERENCES [{fk['ref_schema']}].[{fk['ref_table']}]([{fk['ref_column']}])")
    ddl = f"CREATE TABLE [{t['schema']}].[{t['name']}] (\n" + ",\n".join(lines) + "\n);"
    if t.get("samples"):
        ddl += "\n-- sample rows:\n" + "\n".join(f"-- {s}" for s in t["samples"])
    return ddl


def build_messages(question: str, tables: list[dict], notes: list[str],
                   history: list[dict] | None = None) -> list[dict]:
    schema = "\n\n".join(table_to_ddl(t) for t in tables)
    notes_text = "\n".join(f"- {n}" for n in notes) or "- none"
    user = f"""Database schema:
{schema}

Business rules:
{notes_text}

Question: {question}"""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    # earlier turns (question + the SQL that worked) so follow-ups like "only last month" make sense
    for h in history or []:
        messages.append({"role": "user", "content": f"Question: {h['question']}"})
        messages.append({"role": "assistant", "content": f"```sql\n{h['sql']}\n```"})
    messages.append({"role": "user", "content": user})
    return messages