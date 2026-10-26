
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from searcher import build_code_index


# A small embedding model suitable for a first prototype
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


def create_search_index(chunks):
    """Convert code chunks into embeddings and index them."""

    model = SentenceTransformer(MODEL_NAME)

    # Combine the function name, file path, and code
    # so the model has context when searching.
    documents = [
        f"Name: {chunk['name']}\n"
        f"File: {chunk['file']}\n"
        f"Code:\n{chunk['code']}"
        for chunk in chunks
    ]

    embeddings = model.encode(
        documents,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=True,
    )

    # FAISS needs 32-bit floating-point vectors.
    embeddings = np.asarray(embeddings, dtype="float32")

    # Inner product works as cosine similarity for normalized vectors.
    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    return model, index, embeddings


def search_semantically(question, chunks, model, index, top_k=5):
    """Find code chunks semantically related to a question."""

    query_embedding = model.encode(
        [question],
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    query_embedding = np.asarray(query_embedding, dtype="float32")

    count = min(top_k, len(chunks))
    scores, positions = index.search(query_embedding, count)

    results = []

    for score, position in zip(scores[0], positions[0]):
        if position == -1:
            continue

        chunk = chunks[int(position)]

        results.append({
            "score": float(score),
            "name": chunk["name"],
            "type": chunk["type"],
            "file": chunk["file"],
            "start_line": chunk["start_line"],
            "end_line": chunk["end_line"],
            "code": chunk["code"],
        })

    return results


if __name__ == "__main__":
    print("Reading repository code...")
    chunks = build_code_index()
    print(f"Loaded {len(chunks)} code chunks.")

    print("\nLoading the embedding model...")
    model, index, embeddings = create_search_index(chunks)

    print("\nSemantic search is ready!")

    while True:
        question = input(
            "\nAsk a question about Requests (or type 'exit'): "
        ).strip()

        if question.lower() == "exit":
            print("Goodbye!")
            break

        if not question:
            print("Please enter a question.")
            continue

        results = search_semantically(
            question, chunks, model, index
        )

        if not results:
            print("No matching code was found.")
            continue

        for result in results:
            print("\n" + "=" * 60)
            print(f"Relevance score: {result['score']:.3f}")
            print(f"Name: {result['name']}")
            print(f"Type: {result['type']}")
            print(f"File: {result['file']}")
            print(
                f"Lines: {result['start_line']}-"
                f"{result['end_line']}"
            )
            print("\nCode preview:")
            print(result["code"][:500])
