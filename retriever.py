from llm import LLM
from vectorstore import VectorStore
from db import Table, Column, ForeignKey

class Retriever:
    def __init__(self):
        self.llm = LLM()
        self.vs = VectorStore()

    def get_tables(self, question: str, top_k: int = 4, max_tables: int = 7) -> list[dict]:
        vector = self.llm.embed_query(question)
        hits = self.vs.search("schema", vector, limit=top_k)
        note_hits = self.vs.search("notes", vector, limit=2)
        notes = [p["text"] for _, p in note_hits]
        found: dict[str, dict] = {}
        for score, payload in hits:
            if "table" in payload:
                found[payload["key"]] = payload["table"]

        for _, p in note_hits:
            for name in p["tables"]:
                key = f"dbo.{name}"
                if key not in found:
                    t = self.vs.get("schema", key)
                    if t and "table" in t: found[key] = t["table"]

        # add tables linked by foreign keys (one hop)
        for table in list(found.values()):
            for fk in table["foreign_keys"]:
                key = f"{fk['ref_schema']}.{fk['ref_table']}"
                if key not in found and len(found) < max_tables:
                    linked = self.vs.get("schema", key)
                    if linked and "table" in linked:
                        found[key] = linked["table"]

        return list(found.values()),notes