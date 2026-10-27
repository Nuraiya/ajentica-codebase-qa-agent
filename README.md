# Codebase Q&A Agent

An AI-powered codebase assistant that helps developers explore a Python repository using semantic search, file reading, directory listing, and module summarization.

## Features

- **Semantic code search:** Find relevant functions and classes using natural-language questions.
- **File reading:** Read repository files and explain their contents with the help of a local language model.
- **Directory listing:** List files and subdirectories at a specified repository path.
- **Module summarization:** Identify functions and classes in a Python module and report their line numbers.
- **Source references:** Include relevant file paths and line ranges in code-search answers.
- **Path safety:** Restrict file operations to the configured repository directory.

## Technology Stack

- Python
- Ollama
- Qwen 2.5 3B
- Sentence Transformers
- FAISS
- NumPy


## Chosen Repository

**Repository:** [psf/requests](https://github.com/psf/requests)

**Description:** Requests is a popular Python HTTP library that simplifies sending HTTP requests and interacting with web services.

**Why this repository was selected:** Requests is a Python-based open-source project with a meaningful codebase containing functions, classes, authentication mechanisms, sessions, and HTTP handling. It provides a suitable target for demonstrating semantic code search, source-code exploration, module summarization, and an AI-powered code Q&A agent.

**Local repository path:** `data/repository`


## Project Structure

```text
codebase-qa-agent/
├── agent.py
├── tools.py
├── searcher.py
├── semantic_search.py
├── chunker.py
├── indexer.py
├── requirements.txt
├── README.md
└── data/
    └── repository/
        └── Python repository to analyze
```

## Prerequisites

- Python 3.10 or later, compatible with the installed dependencies
- Git
- Ollama installed and running
- The Qwen 2.5 3B model available through Ollama

## Setup

### 1. Create and activate a virtual environment

On Windows Command Prompt:

```cmd
python -m venv .venv
.venv\Scripts\activate
```

### 2. Install dependencies

```cmd
python -m pip install -r requirements.txt
```

### 3. Install and start the language model

Install Ollama from its official website: https://ollama.com/

Download the model:

```cmd
ollama pull qwen2.5:3b
```

Ensure Ollama is running before launching the agent.

### 4. Clone the repository to analyze

From the project root, clone the Requests library into the expected directory:

```cmd
git clone https://github.com/psf/requests.git data/repository
```

The agent will analyze the Python source files in this repository. If you want to analyze a different Python repository, clone it into `data/repository/` instead.

**Note:** Run this command only when `data/repository/` does not already contain the target repository.

### 5. Run the agent

From the project root:

```cmd
python agent.py
```

Wait for the code index and semantic search model to initialize. Then enter a natural-language question at the `You:` prompt.

Type `exit` to quit.

## Example Queries

**Semantic search**

```text
How does the Requests library handle authentication?
```

**Read and explain a file**

```text
Read the file src/requests/auth.py and explain what it does.
```

**List directory contents**

```text
List the files and directories in the src/requests folder.
```

**Summarize a module**

```text
Summarize module src/requests/auth.py
```


## Example Usage and Outputs

### 1. Directory Listing

**Query:**
`List the files and directories in the src/requests folder.`

**Output:**
The agent lists the directory contents, including `auth.py`, `api.py`, `sessions.py`, `models.py`, and other files in `src/requests/`.

### 2. Semantic Code Search

**Query:**
`Where is HTTPBasicAuth defined, and how does it work?`

**Output:**
The agent identifies `HTTPBasicAuth` in `src/requests/auth.py`, around lines 85–113, and explains how it adds Basic Authentication credentials to an HTTP request.

### 3. File Reading

**Query:**
`Read the file src/requests/auth.py and explain what it does.`

**Output:**
The agent explains that the file implements authentication handlers, including Basic, Proxy Basic, and Digest Authentication.


## How It Works

1. The code indexer extracts functions and classes from the target repository.
2. Sentence Transformers generates embeddings for indexed code.
3. FAISS retrieves code snippets semantically related to a question.
4. The agent selects an appropriate repository tool based on the request.
5. Ollama generates an explanation from retrieved code or file contents when needed.
6. The agent presents the answer and relevant source references.


## Screenshots

### 1. Directory Listing
Demonstrates the agent listing files and subdirectories in the target repository.

![Directory Listing](screenshots/directory_listing.png)

### 2. Semantic Code Search
Demonstrates the agent finding relevant code and providing source file paths and line references.

![Code Search](screenshots/code_search.png)

### 3. File Reading and Explanation
Demonstrates the agent reading a source file and explaining its purpose and key components.

![File Explanation](screenshots/file_explanation.png)


## Security Considerations

File operations use resolved paths and enforce a repository-root boundary. This helps prevent path traversal outside the target repository.

Only analyze repositories you are authorized to access. Review any files or content before sharing them externally.

## Limitations

- Code-search quality depends on the indexed code, embedding model, and similarity ranking.
- Natural-language explanations may contain mistakes and should be verified against the source.
- Tool selection depends on the local language model and may occasionally choose an unsuitable tool or fail to recognize a request.
- Large repositories may require additional indexing time and memory.
- The local language model must be installed and running for AI-generated explanations.

## Future Improvements

- More robust tool selection and argument parsing
- Improved module-level summaries
- Automated tests for repository tools and path safety
- Better error handling and structured source citations
- Support for additional programming languages

## AI Tool Usage

ChatGPT was used to assist with code generation, debugging, troubleshooting, and documentation during development. I reviewed and tested the implementation, and I am responsible for understanding the submitted code.

The project uses a local language model through Ollama and repository tools to search code, read files, list directories, and summarize modules. The agent is intended to answer questions using the selected repository and retrieved code context rather than predefined answers.

## License

Review the licenses of all included dependencies and the target repository before redistributing this project.