from llm import LLM
from vectorstore import VectorStore

llm, vs = LLM(), VectorStore()
vs.ensure_collection("schema")

docs = {
    "dbo.Users": "Table dbo.Users. Columns: UserId, Name, Email, City.",
    "dbo.Orders": "Table dbo.Orders. Columns: OrderId, UserId, OrderDate, TotalAmount.",
    "dbo.Products": "Table dbo.Products. Columns: ProductId, ProductName, Price.",
}
for key, text in docs.items():
    vs.upsert("schema", key, llm.embed_documents([text])[0], {"key": key, "text": text})

for score, p in vs.search("schema", llm.embed_query("how much money did customers spend?"), limit=2):
    print(round(score, 3), p["key"])