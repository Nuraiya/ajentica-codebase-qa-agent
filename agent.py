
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
                    "Explain Python code clearly and accurately using only the "
                    "supplied repository context. "

                    "First, identify the purpose of the relevant file, class, "
                    "function, or module. Then explain its main responsibilities "
                    "and how the code works in simple language. "

                    "When explaining a complete file, describe its overall "
                    "purpose and important classes and functions. Do not merely "
                    "list function signatures. "

                    "Distinguish type annotations, overload declarations, and "
                    "helper functions from the actual implementation. If several "
                    "overload signatures are shown, do not describe them as "
                    "separate implementations unless the context proves that. "

                    "Explain only behavior supported by the supplied code. "
                    "Do not guess about security, performance, or behavior that "
                    "the context does not establish. If something is unclear, "
                    "say so. "

                    "Mention relevant repository-relative file paths and line "
                    "numbers when available. Do not invent line numbers or "
                    "sources. If the context is insufficient to answer, explain "
                    "what information is missing. "

                    "Keep the answer organized and beginner-friendly. "
                    "Use short paragraphs or bullet points when helpful. "
                    "If the question is unrelated to the repository, explain "
                    "that your role is to answer questions about this codebase."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Question: {question}\n\n"
                    f"Repository context:\n{context}"
                ),
            },
        ],
    )
    return response["message"]["content"]




def answer_question(question, chunks, model, index):
    """Let the local LLM choose a repository tool dynamically."""
    question = question.strip()

    if not question:
        return "Please enter a question."

    tools = [
        {
            "type": "function",
            "function": {
                "name": "search_code",
                "description": (
                    "Search the indexed source code to find where a specific function, "
                    "class, variable, behavior, or feature is implemented. Use this "
                    "when the user asks where something is defined, how a specific "
                    "implementation works, or which code handles a behavior."
                    "Do not use this to list directory contents or read an entire file."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "What code to find"
                        }
                    },
                    "required": ["query"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": (
                    "Read and return the actual contents of a repository file. "
                    "Use this when the user asks to read, show, inspect, or explain "
                    "a specific file, or asks for an explanation of the file's contents. "
                    "Pass a repository-relative path such as src/requests/auth.py. "
                    "Do not substitute a module summary when the user requests the file."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Path relative to repository root"
                        }
                    },
                    "required": ["path"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "list_directory",
                "description": (
                    "List the actual files and subdirectories in a repository directory. "
                    "Use this whenever the user asks to list, show, or browse files or "
                    "folders in a directory. Pass a repository-relative directory path, "
                    "such as src/requests. Never use semantic code search to answer "
                    "directory-listing questions."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": (
                                "Repository-relative directory path; "
                                "use . for the root"
                            )
                        }
                    },
                    "required": ["path"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "summarize_module",
                "description": (
                    "Summarize the structure of a Python module by identifying its "
                    "classes and functions. Use this when the user explicitly asks "
                    "to summarize a module or describe its overall structure. "
                    "Do not use this when the user asks to read a file's contents "
                    "or locate a specific function or class."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "module_name": {
                            "type": "string",
                            "description": "Python module file path"
                        }
                    },
                    "required": ["module_name"]
                }
            }
        }
    ]

    response = ollama.chat(
        model=LLM_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an agent that answers questions about a Python repository. "
                    "Choose tools based on the user's intent, not just matching words. "
                    "For directory listings, use list_directory. For requests to read, "
                    "show, inspect, or explain a specific file, use read_file first. "
                    "For questions about where a specific function or class is defined "
                    "or how its implementation works, use search_code. For explicit "
                    "module summaries, use summarize_module. Do not use summarize_module "
                    "as a substitute for reading a file or searching for a definition. "
                    "Base repository answers on tool results. Never invent source details, "
                    "line numbers, or behavior. If the available results are insufficient, "
                    "say what is missing. For unrelated questions, politely explain that "
                    "you answer questions about this repository."
                )
            },
            {"role": "user", "content": question}
        ],
        tools=tools
    )

    message = response["message"]
    tool_calls = message.get("tool_calls", [])

    # If the model does not choose a tool, use semantic search as a
    # fallback rather than generating an unsupported answer.
    if not tool_calls:
        results = search_code(
            question, chunks, model, index, limit=TOP_K
        )
        if not results or results[0]["score"] < 0.20:
            return "I couldn't find sufficiently relevant code in this repository."

        selected_name = "search_code"
        arguments = {"query": question}
    else:
        selected = tool_calls[0]["function"]
        selected_name = selected["name"]
        arguments = selected.get("arguments", {})

    if selected_name == "search_code":
        results = search_code(
            arguments.get("query", question),
            chunks,
            model,
            index,
            limit=TOP_K
        )

        if not results or results[0]["score"] < 0.20:
            return "I couldn't find sufficiently relevant code in this repository."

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

        answer = answer_with_context(
            question, "\n\n---\n\n".join(context_parts)
        )
        return answer + "\n\nSources:\n" + "\n".join(sources)

    if selected_name in {"read_file", "list_directory"}:
        path = arguments.get("path", ".").replace("\\", "/")
        if path.startswith("data/repository/"):
            path = path[len("data/repository/"):]

        if selected_name == "read_file":
            content = read_file(path)
            if content.startswith(
                ("File not found:", "Could not read file:", "Path must stay")
            ):
                return content
            return answer_with_context(
                question, f"Actual contents of {path}:\n\n{content}"
            ) + f"\n\nSource: {path}"

        return list_directory(path)

    if selected_name == "summarize_module":
        module_name = arguments.get("module_name", "")
        module_name = module_name.replace("\\", "/")
        if module_name.startswith("data/repository/"):
            module_name = module_name[len("data/repository/"):]

        summary = summarize_module(module_name, chunks)
        if summary.startswith(("File not found:", "Could not read file:")):
            return summary

        return answer_with_context(
            question,
            f"Module information for {module_name}:\n\n{summary}"
        ) + f"\n\nSource: {module_name}"

    return (
        "The model selected an unsupported tool. "
        "Please try rephrasing your question."
    )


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
