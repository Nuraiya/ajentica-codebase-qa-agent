
from pathlib import Path
from chunker import chunk_python_file


REPOSITORY_PATH = Path("data/repository")


def build_code_index():
    """Collect functions and classes from all Python files."""

    all_chunks = []

    for file_path in REPOSITORY_PATH.rglob("*.py"):
        if any(
            part in {".git", ".venv", "__pycache__", "node_modules"}
            for part in file_path.parts
        ):
            continue

        chunks = chunk_python_file(file_path)
        all_chunks.extend(chunks)

    return all_chunks


def search_code(query, chunks, limit=5):
    """Find code chunks containing words from the query."""

    query_words = set(query.lower().split())
    results = []

    for chunk in chunks:
        searchable_text = (
            chunk["name"] + " " + chunk["code"]
        ).lower()

        score = sum(
            1 for word in query_words if word in searchable_text
        )

        if score > 0:
            results.append((score, chunk))

    results.sort(key=lambda item: item[0], reverse=True)

    return [chunk for score, chunk in results[:limit]]


if __name__ == "__main__":
    code_index = build_code_index()

    print(f"Indexed {len(code_index)} functions and classes.")

    question = input("\nWhat do you want to search for? ")
    results = search_code(question, code_index)

    if not results:
        print("\nNo matching code found.")
    else:
        for result in results:
            print("\n" + "=" * 60)
            print(f"Name: {result['name']}")
            print(f"Type: {result['type']}")
            print(f"File: {result['file']}")
            print(
                f"Lines: {result['start_line']}-"
                f"{result['end_line']}"
            )
            print("\nCode preview:")
            print(result["code"][:500])
