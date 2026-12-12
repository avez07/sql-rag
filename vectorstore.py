import os
import uuid
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct


class VectorStore:
    def __init__(self):
        self.client = QdrantClient(
            url=os.environ.get("QDRANT_URL", "http://localhost:6333")
        )
        self.prefix = os.environ.get("COLLECTION_PREFIX", "sqlrag")

    def name(self, kind: str) -> str:
        return f"{self.prefix}_{kind}"

    def ensure_collection(self, kind: str, size: int = 768):
        if not self.client.collection_exists(self.name(kind)):
            self.client.create_collection(
                collection_name=self.name(kind),
                vectors_config=VectorParams(size=size, distance=Distance.COSINE),
            )

    def upsert(self, kind: str, key: str, vector: list[float], payload: dict):
        self.client.upsert(
            collection_name=self.name(kind),
            points=[
                PointStruct(
                    id=str(uuid.uuid5(uuid.NAMESPACE_URL, key)),
                    vector=vector,
                    payload=payload,
                )
            ],
        )

    def get(self, kind: str, key: str):
        pid = str(uuid.uuid5(uuid.NAMESPACE_URL, key))
        res = self.client.retrieve(
            collection_name=self.name(kind), ids=[pid], with_payload=True
        )
        return res[0].payload if res else None

    def search(self, kind: str, vector: list[float], limit: int = 6):
        res = self.client.query_points(
            collection_name=self.name(kind),
            query=vector,
            limit=limit,
            with_payload=True,
        )
        return [(p.score, p.payload) for p in res.points]
