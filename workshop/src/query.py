import sys
import requests
from pathlib import Path
import chromadb

sys.path.insert(0, str(Path(__file__).parent))
import config


def get_embedding(text):
    response = requests.post(
        f"{config.OLLAMA_BASE_URL}/api/embeddings",
        json={"model": config.EMBEDDING_MODEL, "prompt": text},
    )
    response.raise_for_status()
    return response.json()["embedding"]


def query_chroma(query_text, n_results=6):
    client = chromadb.HttpClient(host=config.CHROMA_HOST, port=8000)

    collection = client.get_collection(name=config.COLLECTION_NAME)

    query_embedding = get_embedding(query_text)

    results = collection.query(query_embeddings=[query_embedding], n_results=n_results)

    return results


def generate_response(query, context):
    prompt = f"""Context information:
{context}

Question: {query}

Instructions: Answer the question based on the context above. If the context doesn't contain relevant information, say so. Cite your sources using [source filename]."""

    response = requests.post(
        f"{config.OLLAMA_BASE_URL}/api/generate",
        json={"model": config.GENERATION_MODEL, "prompt": prompt, "stream": False},
    )
    response.raise_for_status()
    return response.json()["response"]


def main():
    print("Local RAG Query Engine")
    print("=" * 40)
    print("Ask questions about your documents (or 'quit' to exit)")
    print()

    while True:
        query = input("You: ").strip()
        if query.lower() in ["quit", "exit", "q"]:
            break

        print("Searching knowledge base...")
        results = query_chroma(query)

        context = "\n\n".join(results["documents"][0])
        sources = list(set([m["source"] for m in results["metadatas"][0]]))

        print("Generating response...")
        response = generate_response(query, context)

        print(f"\nAI: {response}\n")
        print(f"Sources: {', '.join(sources)}\n")


if __name__ == "__main__":
    main()
