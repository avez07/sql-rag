import os
import time
from contextlib import contextmanager
import pyodbc
from db import execute_select, get_table_names, stream_select
from export import export_rows, FORMATS
from guard import validate, extract_sql, UnsafeSQL
from llm import LLM
from prompts import build_messages
from retriever import Retriever

@contextmanager
def timed(timings: dict, name: str):
    start = time.perf_counter()
    try:
        yield
    finally:
        timings[name] = timings.get(name, 0.0) + time.perf_counter() - start


def format_timings(timings: dict) -> str:
    total = sum(timings.values()) or 1e-9
    lines = [f"  {k:<22}{v:7.2f}s  {v / total * 100:5.1f}%"
             for k, v in sorted(timings.items(), key=lambda kv: -kv[1])]
    lines.append(f"  {'TOTAL':<22}{total:7.2f}s")
    return "\n".join(lines)


PAGE_SIZE = int(os.environ.get("PAGE_SIZE", "200"))


class Pipeline:
    def __init__(self, max_retries: int = 3, history_turns: int = 3):
        self.history: list[dict] = []
        self.history_turns = history_turns
        self.last: dict | None = None  # most recent result, used by next_page() and export()
        self.llm = LLM()
        self.retriever = Retriever()
        self.allowed = get_table_names()
        self.max_retries = max_retries

        # warm both models once so the first real question isn't slow
        self.llm.embed_query("warmup")
        self.llm.chat([{"role": "user", "content": "hi"}])

    def ask(self, question: str) -> dict:
        t = {}
        with timed(t, "retrieval"):
            search_text = question
            if not question.isascii():  # the embed model works best in English
                with timed(t, "translate"):
                    search_text = self.llm.chat([{"role": "user", "content":
                        "Translate this question to English. Return only the translation.\n" + question}]).strip()
            # include the previous question so a short follow-up still finds the right tables
            if self.history:
                search_text = f"{self.history[-1]['question']} {search_text}"
            tables, notes = self.retriever.get_tables(search_text)
        with timed(t, "build_prompt"):
            messages = build_messages(question, tables, notes, self.history)

        error = sql = None
        for attempt in range(1, self.max_retries + 1):
            with timed(t, "llm_sql"):
                reply = self.llm.chat(messages)
            sql = extract_sql(reply)
            try:
                with timed(t, "validate"):
                    validate(sql, self.allowed)
                with timed(t, "db_execute"):
                    columns, rows, truncated = execute_select(sql, max_rows=PAGE_SIZE)
                break
            except (UnsafeSQL, pyodbc.Error) as e:
                error = str(e)
                print(f"attempt {attempt} failed: {error}")
                messages.append({"role": "assistant", "content": reply})
                messages.append({"role": "user", "content":
                    f"That query failed with this error:\n{error}\nFix it and return only the corrected SQL."})
        else:
            return {"sql": sql, "error": error, "timings": t,
                    "answer": "I could not build a working query."}

        self.last = {"sql": sql, "columns": columns, "offset": 0, "name": question}
        self.history.append({"question": question, "sql": sql})
        self.history = self.history[-self.history_turns:]
        with timed(t, "llm_answer"):
            answer = self.answer(question, columns, rows, truncated)
        return {"sql": sql, "columns": columns, "rows": rows, "truncated": truncated,
                "answer": answer, "timings": t}

    def next_page(self) -> dict:
        """Fetch the next PAGE_SIZE rows of the last query."""
        if not self.last:
            return {"error": "No previous query."}
        self.last["offset"] += PAGE_SIZE
        validate(self.last["sql"], self.allowed)
        columns, rows, truncated = execute_select(self.last["sql"], max_rows=PAGE_SIZE,
                                                  offset=self.last["offset"])
        return {"columns": columns, "rows": rows, "truncated": truncated, "offset": self.last["offset"]}

    def export(self, fmt: str) -> dict:
        """Export ALL rows of the last query (streamed from the database) to excel / pdf / csv."""
        if not self.last:
            return {"error": "Nothing to export yet. Ask a question first."}
        validate(self.last["sql"], self.allowed)
        columns, rows = stream_select(self.last["sql"])
        return export_rows(columns, rows, fmt, self.last["name"])

    def answer(self, question, columns, rows, truncated) -> str:
        if not rows:
            return "The query returned no matching data."
        if len(rows) == 1 and len(rows[0]) == 1:  # single value: no LLM call needed
            value = rows[0][0]
            value = f"{value:,}" if isinstance(value, int) else value
            return f"{columns[0]}: {value}"
        more = " (more rows exist)" if truncated else ""
        prompt = (f"Question: {question}\nColumns: {columns}\n"
                  f"First rows: {rows[:30]}\nRows returned: {len(rows)}{more}\n"
                  "Answer the question briefly using only this data. Do not calculate new totals. "
                  "Reply in the same language as the question.")
        return self.llm.chat([{"role": "user", "content": prompt}])

HELP = ("Commands: next (next page) | export excel / pdf / csv (all rows) | reset (clear history) | exit\n"
        "You can ask in any language.")


def _show_page_hint(p: Pipeline, truncated: bool):
    if truncated:
        print(f"\nMore than {PAGE_SIZE} rows. Type 'next' for the next page, or "
              "'export excel' / 'export pdf' / 'export csv' to save all rows to a file.")


def main():
    p = Pipeline()
    print(HELP)
    while True:
        try:
            q = input("\nAsk (or 'exit'): ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        low = q.lower()
        if not q:
            continue
        if low == "exit":
            break
        if low == "reset":
            p.history.clear()
            p.last = None
            print("History cleared.")
            continue
        if low == "next":
            r = p.next_page()
            if "error" in r:
                print(r["error"])
                continue
            print(f"\nRows {r['offset'] + 1}-{r['offset'] + len(r['rows'])}:")
            print(r["columns"])
            for row in r["rows"]:
                print(row)
            _show_page_hint(p, r["truncated"])
            continue
        if low.startswith("export"):
            fmt = low.split(maxsplit=1)[1] if " " in low else ""
            if fmt not in FORMATS:
                print("Usage: export excel | export pdf | export csv")
                continue
            r = p.export(fmt)
            print(r["error"] if "error" in r else f"Saved {r['rows']:,} rows -> {r['path']}\n{r['note']}")
            continue
        result = p.ask(q)
        print("\nSQL:", result["sql"])
        print("\nAnswer:", result["answer"])
        _show_page_hint(p, result.get("truncated", False))
        print("\nTimings:\n" + format_timings(result["timings"]))
    handle = os.environ.get("BUYMEACOFFEE_USERNAME")
    if handle:
        print(f"\nEnjoying this? Buy me a coffee: https://www.buymeacoffee.com/{handle}")


if __name__ == "__main__":
    main()
