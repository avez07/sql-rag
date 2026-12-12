from retriever import Retriever
from prompts import build_messages
from llm import LLM

q = "Which customers from Mumbai spent the most?"
tables, notes = Retriever().get_tables(q)
msgs = build_messages(q, tables, notes)
print(msgs[1]["content"])        # check the prompt looks right
print(LLM().chat(msgs))          # see the SQL