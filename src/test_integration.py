import sys
import json
from langchain_ollama import ChatOllama, OllamaEmbeddings
from qdrant_client import QdrantClient
from neo4j import GraphDatabase

def test_integration():
    print("=== Testing Ollama LLM ===")
    try:
        llm = ChatOllama(model="gemma2:2b", num_predict=20)
        res = llm.invoke("Say the word 'Hello' and nothing else.")
        print(f"Ollama response: '{res.content.strip()}'")
    except Exception as e:
        print(f"Ollama failed: {e}")
        
    print("\n=== Testing Ollama Embeddings ===")
    try:
        embeds = OllamaEmbeddings(model="nomic-embed-text")
        vector = embeds.embed_query("Test memory embedding")
        print(f"Embedding successful! Vector dimension: {len(vector)}")
    except Exception as e:
        print(f"Embeddings failed: {e}")

    print("\n=== Testing Qdrant Connection ===")
    try:
        q_client = QdrantClient(host="localhost", port=6333, check_compatibility=False)
        cols = q_client.get_collections().collections
        print(f"Qdrant collections found: {[c.name for c in cols]}")
    except Exception as e:
        print(f"Qdrant failed: {e}")

    print("\n=== Testing Neo4j Connection ===")
    try:
        driver = GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "password"))
        with driver.session() as s:
            res = s.run("RETURN 1 as test")
            print(f"Neo4j test query: {res.single()['test']}")
        driver.close()
    except Exception as e:
        print(f"Neo4j failed: {e}")

if __name__ == "__main__":
    test_integration()
