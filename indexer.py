from db import get_tables
from llm import LLM
from vectorstore import VectorStore
import yaml
with open("descriptions.yaml", encoding="utf-8") as f:
    DESC = yaml.safe_load(f)["tables"]

def index_notes():
    llm, vs = LLM(), VectorStore()
    vs.ensure_collection("notes")
    with open("notes.yaml", encoding="utf-8") as f:
        notes = yaml.safe_load(f)["notes"]
    for i, n in enumerate(notes):
        vs.upsert("notes", f"note{i}", llm.embed_documents([n["text"]])[0], n)
    print(f"Indexed {len(notes)} notes")

def table_to_text(t) -> str:
    cols = ", ".join(f"{c.name} ({c.data_type})" for c in t.columns)
    fks = ", ".join(f"{fk.column} -> {fk.ref_table}" for fk in t.foreign_keys)
    desc = DESC.get(t.name, "")
    text = f"{desc} Table {t.schema}.{t.name}. Columns: {cols}."
    if fks:
        text += f" related to: {fks}."
    if t.samples:
        text += " Sample rows: " + "; ".join(str(s) for s in t.samples) + "."
    return text

def index_schema():
    print('kkk')
    llm, vs =LLM(),VectorStore()
    vs.ensure_collection("schema")
    tables = get_tables()
    for t in tables:
        text = table_to_text(t)
        vector = llm.embed_documents([text])[0]
        vs.upsert("schema", f"{t.schema}.{t.name}",vector,{"key":f"{t.schema}.{t.name}","text":text,"table":t.to_dict()})
    print(f"Indexed{len(tables)} tables")

if __name__ == "__main__":
        index_schema()
        index_notes()