
from pathlib import Path

# Location of the GitHub repository we downloaded
REPOSITORY_PATH = Path("data/repository")


def find_python_files(repository_path):
    """Find Python files inside the downloaded repository."""

    ignored_directories = {
        ".git",
        ".venv",
        "__pycache__",
        "node_modules",
    }

    python_files = []

    for file_path in repository_path.rglob("*.py"):
        # Ignore files inside unnecessary directories
        if any(part in ignored_directories for part in file_path.parts):
            continue

        python_files.append(file_path)

    return python_files


if __name__ == "__main__":
    files = find_python_files(REPOSITORY_PATH)

    print(f"Found {len(files)} Python files:\n")

    for file_path in files[:20]:
        print(file_path)

    if len(files) > 20:
        print(f"\n...and {len(files) - 20} more files.")
