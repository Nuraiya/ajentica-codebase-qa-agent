
import re
import ollama

from searcher import build_code_index
from semantic_search import create_search_index
from tools import (
    search_code,
    read_file,
    list_directory,
    summarize_module,
)

LLM_MODEL = "qwen2.5:3b"
TOP_K = 5


def get_python_path(question):
    """Find a repository-relative Python file path in a question."""
    match = re.search(
        r"(?:(?:data[\\/])?repository[\\/])?((?:src[\\/])[\w./\\-]+\.py)",
        question,
        re.IGNORECASE,
    )

    if not match:
        return None

    return match.group(1).replace("\\", "/")


def answer_with_context(question, context):
    """Use the language model to explain retrieved code."""
    response = ollama.chat(
        model=LLM_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a beginner-friendly Python codebase assistant. "
                    "Answer using the supplied repository context. "
                    "Do not invent code or sources. "
                    "Mention relevant file paths and line numbers when available. "
                    "If the context is insufficient, say so."
                ),
            },
            {
                "role": "user",
                "content": f"Question: {question}\n\nRepository context:\n{context}",
            },
        ],
    )
    return response["message"]["content"]


def answer_question(question, chunks, model, index):
    """Choose an appropriate repository tool for the question."""
    question = question.strip()
    lower_question = question.lower()

    if not question:
        return "Please enter a question."

    path = get_python_path(question)

        # Tool 1: Read a file
    if any(phrase in lower_question for phrase in [
        "read file",
        "read the file",
        "show file",
        "show the file",
        "open file",
        "open the file",
        "explain file",
        "explain the file",
        "what does this file do",
        "what does the file do",
    ]):
        if not path:
            return (
                "Please include a Python file path, "
                "such as src/requests/auth.py."
            )

        content = read_file(path)

        if content.startswith(("File not found:", "Could not read file:")):
            return content

        if any(phrase in lower_question for phrase in [
            "explain",
            "what does",
            "describe",
            "summarize",
            "summarise",
        ]):
            answer = answer_with_context(
                question,
                f"Actual contents of {path}:\n\n{content}",
            )
            return f"{answer}\n\nSource: {path}"

        return content

            # Tool 2: List a directory
    if any(phrase in lower_question for phrase in [
        "list directory",
        "list files",
        "list folder",
        "show directory",
        "show files",
        "show folder",
        "directories in",
        "files in",
        "contents of",
    ]):
        # Prefer a path enclosed in quotes or backticks.
        directory_match = re.search(
            r"[`'\"]((?:data[\\/])?repository[\\/])?"
            r"((?:src[\\/])?[\w.-]+(?:[\\/][\w.-]+)*)[`'\"]",
            question,
            re.IGNORECASE,
        )

        # Otherwise, look for an explicit src/ path.
        if directory_match:
            prefix = directory_match.group(1) or ""
            folder = directory_match.group(2)
            directory = prefix + folder
        else:
            directory_match = re.search(
                r"(?:data[\\/])?repository[\\/](?:src[\\/])?"
                r"[\w.-]+(?:[\\/][\w.-]+)*"
                r"|src[\\/][\w.-]+(?:[\\/][\w.-]+)*",
                question,
                re.IGNORECASE,
            )
            directory = (
                directory_match.group(0)
                if directory_match
                else "."
            )

        directory = directory.replace("\\", "/")

        if directory.startswith("data/repository/"):
            directory = directory[len("data/repository/"):]
        elif directory.startswith("repository/"):
            directory = directory[len("repository/"):]

        return list_directory(directory)

    # Tool 3: Summarize a module
    if any(word in lower_question for word in ["summarize module", "summarise module", "summary of module"]):
        if not path:
            return "Please include a Python file path, such as src/requests/auth.py."
        return summarize_module(path, chunks)

    # Tool 4: Semantic code search, followed by an AI answer
    results = search_code(question, chunks, model, index, limit=TOP_K)

    if not results:
        return "I couldn't find relevant code in this repository."

    if results[0]["score"] < 0.20:
        return "I couldn't find sufficiently relevant code. Try rephrasing your question."

    context_parts = []
    sources = []

    for item in results:
        context_parts.append(
            f"Name: {item['name']}\n"
            f"Type: {item['type']}\n"
            f"File: {item['file']}\n"
            f"Lines: {item['start_line']}-{item['end_line']}\n"
            f"Code:\n{item['code']}"
        )

        source = (
            f"- {item['file']}, "
            f"lines {item['start_line']}-{item['end_line']}"
        )
        if source not in sources:
            sources.append(source)

    context = "\n\n---\n\n".join(context_parts)
    answer = answer_with_context(question, context)

    return answer + "\n\nSources:\n" + "\n".join(sources)


def main():
    print("Reading repository code...")
    chunks = build_code_index()
    print(f"Loaded {len(chunks)} functions and classes.")

    print("\nBuilding semantic search index...")
    model, index, _ = create_search_index(chunks)

    print("\nCodebase Q&A Agent is ready!")
    print("Ask about the code, or try reading a file, listing a directory,")
    print("or summarizing a module. Type 'exit' to quit.\n")

    while True:
        question = input("You: ").strip()

        if question.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break

        try:
            answer = answer_question(question, chunks, model, index)
            print(f"\nAgent: {answer}\n")
        except Exception as error:
            print(f"\nAn error occurred: {error}")
            print("Check the question and repository file path.\n")


if __name__ == "__main__":
    main()
