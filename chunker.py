
import ast
from pathlib import Path


REPOSITORY_PATH = Path("data/repository")


def chunk_python_file(file_path):
    """Split a Python file into class and function chunks."""

    try:
        source_code = file_path.read_text(
            encoding="utf-8"
        )
        tree = ast.parse(source_code)
    except (OSError, UnicodeDecodeError, SyntaxError) as error:
        print(f"Skipping {file_path}: {error}")
        return []

    lines = source_code.splitlines()
    chunks = []

    for node in ast.walk(tree):
        if isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef),
        ):
            start_line = node.lineno
            end_line = node.end_lineno

            code = "\n".join(lines[start_line - 1:end_line])

            chunks.append({
                "file": str(file_path),
                "name": node.name,
                "type": type(node).__name__,
                "start_line": start_line,
                "end_line": end_line,
                "code": code,
            })

    return sorted(chunks, key=lambda chunk: chunk["start_line"])


if __name__ == "__main__":
    example_file = (
        REPOSITORY_PATH / "src" / "requests" / "api.py"
    )

    chunks = chunk_python_file(example_file)

    print(f"Found {len(chunks)} code chunks in {example_file}\n")

    for chunk in chunks[:5]:
        print(
            f"{chunk['type']}: {chunk['name']} "
            f"(lines {chunk['start_line']}-{chunk['end_line']})"
        )
        print(chunk["code"][:200])
        print("-" * 50)
