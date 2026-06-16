import uuid
from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.http import models

class QdrantMemoryManager:
    def __init__(self, host: str = "localhost", port: int = 6333):
        self.client = QdrantClient(host=host, port=port, check_compatibility=False)

    def create_collection(self, collection_name: str, vector_size: int = 768):
        """Creates a vector collection if it doesn't already exist."""
        collections = self.client.get_collections().collections
        exists = any(c.name == collection_name for c in collections)
        
        if not exists:
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=models.VectorParams(
                    size=vector_size,
                    distance=models.Distance.COSINE
                )
            )
            print(f"Collection '{collection_name}' created successfully.")
        else:
            print(f"Collection '{collection_name}' already exists.")

    def upsert_memory(
        self,
        collection_name: str,
        agent_id: str,
        memory_text: str,
        vector: List[float],
        memory_type: str = "episodic",
        importance: float = 0.5,
        emotional_tone: str = "neutral",
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Upserts an agent memory vector with payload metadata."""
        memory_id = str(uuid.uuid4())
        
        payload = {
            "agent_id": agent_id,
            "memory_type": memory_type,
            "importance": importance,
            "emotional_tone": emotional_tone,
            "content": memory_text,
            **(metadata or {})
        }
        
        self.client.upsert(
            collection_name=collection_name,
            points=[
                models.PointStruct(
                    id=memory_id,
                    vector=vector,
                    payload=payload
                )
            ]
        )
        return memory_id

    def search_memories(
        self,
        collection_name: str,
        agent_id: str,
        query_vector: List[float],
        limit: int = 5,
        importance_threshold: float = 0.0
    ) -> List[Dict[str, Any]]:
        """Queries the vector database for similar agent memories."""
        
        # Filter memories belonging only to this specific agent
        filter_conditions = [
            models.FieldCondition(
                key="agent_id",
                match=models.MatchValue(value=agent_id)
            )
        ]
        
        if importance_threshold > 0.0:
            filter_conditions.append(
                models.FieldCondition(
                    key="importance",
                    range=models.Range(gte=importance_threshold)
                )
            )

        search_result = self.client.query_points(
            collection_name=collection_name,
            query=query_vector,
            query_filter=models.Filter(must=filter_conditions),
            limit=limit
        )
        
        return [
            {
                "id": hit.id,
                "score": hit.score,
                "content": hit.payload.get("content", ""),
                "memory_type": hit.payload.get("memory_type", "episodic"),
                "importance": hit.payload.get("importance", 0.5),
                "emotional_tone": hit.payload.get("emotional_tone", "neutral"),
                "metadata": {k: v for k, v in hit.payload.items() if k not in ["content", "agent_id"]}
            }
            for hit in search_result.points
        ]
