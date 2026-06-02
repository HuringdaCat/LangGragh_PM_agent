# graph.py
import sqlite3
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver
from typing import Literal

from state import PMState
from prompts import build_prompt

# ── Nodes ─────────────────────────────────────────────────────

def task_router(state: PMState) -> PMState:
    """Classify the task, assign a role, and set complexity."""
    # In practice, run a cheap local LLM call here to classify
    # For now, stub with rule-based logic
    desc = state["task_description"].lower()
    if any(w in desc for w in ["code", "implement", "fix", "debug"]):
        state["role"] = "ai_engineer"
    elif any(w in desc for w in ["research", "analyze", "summarize"]):
        state["role"] = "ai_analyst"
    elif any(w in desc for w in ["approve", "decide", "review strategy"]):
        state["role"] = "you"
    else:
        state["role"] = "ai_writer"

    # Complexity heuristic — upgrade to LLM call for production
    state["complexity"] = "high" if len(desc) > 200 else "low"
    state["status"] = "in_progress"
    return state


def human_node(state: PMState) -> PMState:
    """
    LangGraph will interrupt BEFORE this node and wait for your input.
    You respond via graph.update_state() in the CLI or UI.
    """
    # When resumed, state["output"] will contain your response
    return state


def collab_node(state: PMState) -> PMState:
    """
    Interrupt and send a notification (Slack, email, etc.).
    Resume when collaborator submits their response externally.
    """
    # Notification hook goes here (e.g. send Slack DM)
    print(f"[NOTIFY] Task {state['task_id']} waiting on collaborator.")
    return state


def agent_node(state: PMState) -> PMState:
    """Build the prompt, retrieve relevant memory, hand off to model_router."""
    from chromadb_client import retrieve_context   # created separately
    state["context"] = retrieve_context(state["task_description"], n=5)
    return state


def model_router(state: PMState) -> Literal["ollama_node", "api_node"]:
    """Conditional edge — returns the name of the next node to run."""
    if state["complexity"] == "low":
        return "ollama_node"
    return "api_node"


def ollama_node(state: PMState) -> PMState:
    from langchain_ollama import ChatOllama
    llm = ChatOllama(model="mistral-nemo:latest")   # swap to qwen2.5:7b for speed
    prompt = build_prompt(state)
    state["output"] = str(llm.invoke(prompt).content)
    return state


def api_node(state: PMState) -> PMState:
    from langchain_anthropic import ChatAnthropic
    llm = ChatAnthropic(model="claude-sonnet-4-6")
    prompt = build_prompt(state)
    state["output"] = str(llm.invoke(prompt).content)
    return state


def output_collector(state: PMState) -> PMState:
    """Validate and normalise output from any branch."""
    state["status"] = "done"
    state["history"].append({
        "task_id": state["task_id"],
        "role": state["role"],
        "output": state["output"],
    })
    return state


def state_writer(state: PMState) -> PMState:
    """Persist to SQLite via LangGraph's checkpointer (handled automatically)."""
    # Additional persistence (e.g. write to your task DB) goes here
    return state


# ── Route after task_router ───────────────────────────────────
def route_to_role(state: PMState):
    role = state["role"]
    if role == "you":
        return "human_node"
    elif role == "collaborator":
        return "collab_node"
    else:
        return "agent_node"


# ── Build the graph ───────────────────────────────────────────
def build_graph():
    conn = sqlite3.connect("checkpoints.db", check_same_thread=False)
    memory = SqliteSaver(conn)

    g = StateGraph(PMState)
    g.add_node("task_router",      task_router)
    g.add_node("human_node",       human_node)
    g.add_node("collab_node",      collab_node)
    g.add_node("agent_node",       agent_node)
    g.add_node("ollama_node",      ollama_node)
    g.add_node("api_node",         api_node)
    g.add_node("output_collector", output_collector)
    g.add_node("state_writer",     state_writer)

    g.set_entry_point("task_router")

    # Conditional fan-out from router
    g.add_conditional_edges("task_router", route_to_role, {
        "human_node":  "human_node",
        "collab_node": "collab_node",
        "agent_node":  "agent_node",
    })

    # Human and collab both flow to output_collector when resumed
    g.add_edge("human_node",  "output_collector")
    g.add_edge("collab_node", "output_collector")

    # AI agent routes to model, then collects
    g.add_conditional_edges("agent_node", model_router, {
        "ollama_node": "ollama_node",
        "api_node":    "api_node",
    })
    g.add_edge("ollama_node", "output_collector")
    g.add_edge("api_node",    "output_collector")

    g.add_edge("output_collector", "state_writer")
    g.add_edge("state_writer", END)

    return g.compile(
        checkpointer=memory,
        interrupt_before=["human_node", "collab_node"]  # pause for humans
    )
