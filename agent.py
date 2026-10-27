
import ast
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

                    "You explain Python code to beginners. "
                    "Answer using ONLY the supplied code context. "
                    "When the question asks about one specific method, explain only "
                    "what that method's displayed implementation does. "
                    "Do not import behavior from neighboring classes or methods. "
                    "Do not claim the method performs an operation unless that operation "
                    "is visible in the supplied code. "
                    "Clearly distinguish visible behavior from what a called helper "
                    "function might do. "
                    "If a detail cannot be confirmed from the supplied code, say so. "
                    "Be concise and use numbered steps when helpful."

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


    # Answer questions about a specific indexed function or method
    # using only that function's actual source code.

    # Handle requests for a specific class method directly.
    method_match = re.search(
        r"\b(class|method|function)\s+"
        r"([A-Za-z_]\w*)\.([A-Za-z_]\w*)",
        question,
        re.IGNORECASE,
    )

    if method_match:
        class_name = method_match.group(2)
        method_name = method_match.group(3)

        class_chunks = [
            chunk for chunk in chunks
            if chunk["name"] == class_name
            and chunk["type"] == "ClassDef"
        ]

        for class_chunk in class_chunks:
            try:
                tree = ast.parse(class_chunk["code"])
                class_node = next(
                    node for node in ast.walk(tree)
                    if isinstance(node, ast.ClassDef)
                    and node.name == class_name
                )

                method_node = next(
                    node for node in class_node.body
                    if isinstance(
                        node,
                        (ast.FunctionDef, ast.AsyncFunctionDef),
                    )
                    and node.name == method_name
                )

                lines = class_chunk["code"].splitlines()
                method_code = "\n".join(
                    lines[method_node.lineno - 1:method_node.end_lineno]
                )

                context = (
                    f"File: {class_chunk['file']}\n"
                    f"Method: {class_name}.{method_name}\n"
                    f"Actual method code:\n{method_code}"
                )

                return answer_with_context(question, context)
                print("DEBUG — EXACT METHOD CONTEXT:\n", context)

            except (StopIteration, SyntaxError):
                continue

    # Read a specifically requested Python file directly.
    requested_path = get_python_path(question)

    if requested_path and any(
        word in question.lower()
        for word in ("read", "show", "inspect", "explain")
    ):
        content = read_file(requested_path)

        if content.startswith(
            ("File not found:", "Could not read file:", "Path must stay")
        ):
            return content

        return answer_with_context(
            question,
            f"Actual contents of {requested_path}:\n\n{content}"
        ) + f"\n\nSource: {requested_path}"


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
        "Follow these tool-selection rules strictly. "
        "If the user names a specific file and asks to read, show, inspect, "
        "or explain that file, you MUST call read_file first with the "
        "repository-relative file path. Do not call search_code first for "
        "these requests. After reading the file, answer using its actual contents. "
        "If the user asks to list directory contents, use list_directory. "
        "If the user asks where a specific function or class is defined, or "
        "how its implementation works without asking to read a specific file, "
        "use search_code. If the user explicitly asks for a module summary, "
        "use summarize_module. Never substitute a module summary or semantic "
        "search results for a requested file read. "
        "Base repository answers on actual tool results. Never invent source "
        "details, line numbers, or behavior. If the results do not contain "
        "enough information, say so clearly. For unrelated questions, explain "
        "that you answer questions about this repository."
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
