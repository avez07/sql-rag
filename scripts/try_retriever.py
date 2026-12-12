from retriever import Retriever

r = Retriever()
for q in ["Which customers from Mumbai spent the most?", "list users with their orders"]:
    print(q)
    for t in r.get_tables(q):
        print("  ", t["schema"], t["name"])