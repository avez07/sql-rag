import os
import ollama
from dotenv import load_dotenv

load_dotenv()

class LLM:
    def __init__(self):
        self.client = ollama.Client(host=os.environ.get("OLLAMA_HOST","http://localhost:11434"))
        self.chat_model = os.environ.get("LLM_MODEL", "qwen2.5-coder:1.5b")
        self.embed_model = os.environ.get("EMBED_MODEL", "nomic-embed-text")

    def embed_documents(self,texts:list[str]) -> list[list[float]]:

        input = ["search_document: "+ t for t in texts]
        return self.client.embed(model=self.embed_model,input=input,keep_alive="1h")["embeddings"]

    def embed_query(self,texts:str) -> list[float]:
            input = "search_query: "+  texts
            return self.client.embed(model=self.embed_model,input=input,keep_alive="1h")["embeddings"][0]

    def chat(self,messages:list[dict]) -> str:
         resp = self.client.chat(
              model=self.chat_model,
              messages=messages,
              keep_alive="1h",
              options={"temperature": 0, "num_ctx": 8192,"num_predict": 300},
              )
         return resp["message"]["content"]
