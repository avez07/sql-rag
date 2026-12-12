from llm import LLM

llm = LLM()
v = llm.embed_query("customers from Mumbai")
print("vector size:", len(v))          # must be 768
print(llm.chat([{"role": "user", "content": "Write a T-SQL query that returns the top 5 rows of a table named Users."}]))
