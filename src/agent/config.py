from langchain_ollama import ChatOllama, OllamaEmbeddings

# M5 MacBook Air 16GB Optimized configuration
# We default to gemma2:2b or llama3.1:latest based on availability
LLM_MODEL = "gemma2:2b"
EMBEDDING_MODEL = "nomic-embed-text"

def get_llm():
    return ChatOllama(
        model=LLM_MODEL,
        temperature=0.7,
        num_predict=512
    )

def get_embeddings():
    return OllamaEmbeddings(
        model=EMBEDDING_MODEL
    )
