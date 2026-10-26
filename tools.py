from pathlib import Path

from searcher import build_code_index
from semantic_search import create_search_index, search_semantically


REPOSITORY_PATH = Path("data/repository").resolve()


def get_safe_path(relative_path="."):
    """Resolve a path and prevent access outside the repository."""

    target = (REPOSITORY_PATH / relative_path).resolve()

    if not target.is_relative_to(REPOSITORY_PATH):
        raise ValueError("Path must stay inside the repository.")

    return target


def search_code(question, chunks, model, index, limit=5):
    """Search for code by the meaning of a question."""

    return search_semantically(
        question,
        chunks,
        model,
        index,
        top_k=limit,
    )


def read_file(relative_path, max_chars=12000):
    """Read a text file inside the repository."""

    path = get_safe_path(relative_path)

    if not path.is_file():
        return f"File not found: {relative_path}"

    try:
        content = path.read_text(encoding="utf-8")
        return content[:max_chars]
    except (OSError, UnicodeError) as error:
        return f"Could not read file: {error}"


def list_directory(relative_path="."):
    """List files and folders inside a repository directory."""

    path = get_safe_path(relative_path)

    if not path.is_dir():
        return f"Directory not found: {relative_path}"

    entries = []

    try:
        for item in sorted(path.iterdir(), key=lambda p: p.name.lower()):
            if item.name == ".git" or item.name == "__pycache__":
                continue

            kind = "DIR " if item.is_dir() else "FILE"
            entries.append(f"{kind}  {item.name}")

        return "\n".join(entries) if entries else "Directory is empty."

    except OSError as error:
        return f"Could not list directory: {error}"


def summarize_module(relative_path, chunks):
    """Summarize a Python module using its functions and classes."""

    path = get_safe_path(relative_path)

    if not path.is_file() or path.suffix != ".py":
        return "Please provide the path to an existing Python file."

    matching_chunks = [
        chunk for chunk in chunks
        if Path(chunk["file"]).resolve() == path
    ]

    if not matching_chunks:
        return (
            f"No indexed functions or classes were found in "
            f"{relative_path}."
        )

    summary = [
        f"Python module: {relative_path}",
        "",
        "Functions and classes:",
    ]

    for chunk in matching_chunks:
        summary.append(
            f"- {chunk['type']}: {chunk['name']} "
            f"(lines {chunk['start_line']}-{chunk['end_line']})"
        )

    return "\n".join(summary)


if __name__ == "__main__":
    print("Loading repository index...")
    code_chunks = build_code_index()
    print(f"Loaded {len(code_chunks)} functions and classes.")

    print("\nLoading semantic search model...")
    model, index, _ = create_search_index(code_chunks)

    print("\nAvailable tools:")
    print("1. Search code")
    print("2. Read a file")
    print("3. List a directory")
    print("4. Summarize a Python module")
    print("5. Exit")

    while True:
        choice = input("\nChoose a tool (1-5): ").strip()

        if choice == "1":
            question = input("What code do you want to find? ").strip()
            results = search_code(question, code_chunks, model, index)

            if not results:
                print("No matching code found.")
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
                    print(f"Relevance: {result['score']:.3f}")
                    print("\nCode preview:")
                    print(result["code"][:500])

        elif choice == "2":
            path = input("Repository-relative file path: ").strip()
            print(read_file(path))

        elif choice == "3":
            path = input(
                "Directory path (press Enter for repository root): "
            ).strip()
            print(list_directory(path or "."))

        elif choice == "4":
            path = input("Python module path: ").strip()
            print(summarize_module(path, code_chunks))

        elif choice == "5":
            print("Goodbye!")
            break

        else:
            print("Please choose a number from 1 to 5.")
