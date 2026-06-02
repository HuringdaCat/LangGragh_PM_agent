# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

LangGraph-based AI Project Manager agent system. Runs locally on Apple Silicon (Mac Studio) using Ollama for inference, with optional Claude API fallback for high-complexity tasks.

## Environment Setup

```bash
# Initial setup (run once)
bash setup_env.sh

# Activate the virtual environment
source ~/.venvs/ai-pm-agent/bin/activate
```

The venv lives at `~/.venvs/ai-pm-agent` (outside the repo). Always activate it before running any Python code.

Copy `.env` and fill in keys before running:
- `ANTHROPIC_API_KEY` — only needed for Claude API routing (high-complexity tasks)
- `OLLAMA_BASE_URL` — defaults to `http://localhost:11434`

## Running the System

```bash
# Start the interactive CLI
python main.py

# Quick one-shot task (no interactive loop)
python -c "from main import run_task; run_task('Write a project status update for the Q2 sprint')"
```

## Technology Stack

| Layer | Choice |
|---|---|
| Orchestration | LangGraph 0.2.x + LangChain Core 0.3.x |
| Checkpointing | `langgraph-checkpoint-sqlite` 3.x → `checkpoints.db` |
| Local inference | Ollama — `mistral-nemo:12b` (agentic), `qwen2.5:14b` (code/structured) |
| Cloud inference | Claude `claude-sonnet-4-6` via `langchain-anthropic` |
| Vector memory | ChromaDB (persistent, stored in `.chromadb/`) |
| State validation | Python TypedDict (`PMState` in `state.py`) |

## File Map

| File | Purpose |
|---|---|
| `state.py` | `PMState` TypedDict — single source of truth for shared state |
| `graph.py` | All LangGraph nodes + `build_graph()` factory |
| `prompts.py` | Role-specific prompt templates + `build_prompt()` |
| `chromadb_client.py` | `retrieve_context()` / `store_context()` wrappers |
| `main.py` | Rich CLI — task entry, human-in-the-loop resume loop |

## Architecture

The graph has a fixed shape:

```
task_router ──(conditional)──► human_node   ──┐
                             ► collab_node  ──┤
                             ► agent_node ──(conditional)──► ollama_node ──┐
                                                           ► api_node    ──┤
                                                                           ▼
                                                                  output_collector
                                                                         │
                                                                   state_writer → END
```

**Routing rules (in `task_router`):**
- Keywords `code/implement/fix/debug` → `ai_engineer` role → `agent_node`
- Keywords `research/analyze/summarize` → `ai_analyst` role → `agent_node`
- Keywords `approve/decide/review strategy` → `you` role → `human_node` (interrupt)
- Anything else → `ai_writer` role → `agent_node`

**Model routing (in `model_router`):**
- `complexity == "low"` (description ≤ 200 chars) → Ollama
- `complexity == "high"` → Claude API

**Human-in-the-loop:** The graph interrupts `before` `human_node` and `collab_node`. `main.py` detects `snapshot.next`, prompts for input, calls `update_state`, then resumes with `invoke(None, config)`.

**Persistence:** SQLite checkpointer (`checkpoints.db`) stores the full state per `thread_id`, so any task can be resumed across sessions. ChromaDB (`.chromadb/`) stores semantic memory of completed task outputs for context retrieval.

## Ollama Model Management

```bash
ollama list                    # see installed models
ollama pull mistral-nemo       # primary agentic model (12b)
ollama pull qwen2.5:14b        # code + structured output
```
