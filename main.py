# main.py — CLI entry point for the AI PM Agent
import uuid
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.markdown import Markdown

from graph import build_graph
from state import PMState
from chromadb_client import store_context

load_dotenv()

console = Console()
_graph = build_graph()


def _make_config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def _initial_state(task_id: str, description: str) -> PMState:
    return PMState(
        task_id=task_id,
        task_description=description,
        role="ai_writer",       # task_router will overwrite this
        complexity="low",
        context=[],
        output=None,
        status="pending",
        history=[],
    )


def run_task(description: str, task_id: str | None = None) -> str | None:
    task_id = task_id or str(uuid.uuid4())[:8]
    config = _make_config(task_id)
    state = _initial_state(task_id, description)

    console.print(Panel(f"[bold]Task[/bold] {task_id}\n{description}", title="New Task"))

    # First run — may interrupt before human_node or collab_node
    result = _graph.invoke(state, config=config)

    # Resume loop: handle any human-in-the-loop interrupts
    while True:
        snapshot = _graph.get_state(config)
        if not snapshot.next:
            break

        next_node = snapshot.next[0]
        console.print(f"\n[yellow]⏸  Paused before:[/yellow] [bold]{next_node}[/bold]")

        if next_node == "human_node":
            human_output = Prompt.ask("[green]Your response[/green]")
        else:
            human_output = Prompt.ask(
                f"[cyan]Collaborator response for task {task_id}[/cyan]"
            )

        _graph.update_state(config, {"output": human_output}, as_node=next_node)
        result = _graph.invoke(None, config=config)

    output = result.get("output") if result else None

    if output:
        console.print(Panel(Markdown(output), title=f"[green]Output — {task_id}[/green]"))
        # Store this output in semantic memory for future tasks
        store_context(task_id, f"Task: {description}\nOutput: {output}")

    return output


def main() -> None:
    console.print(Panel("[bold cyan]AI PM Agent[/bold cyan]", subtitle="local-first · powered by Ollama + Claude"))

    while True:
        console.print()
        description = Prompt.ask("[bold]Describe the task[/bold] (or 'quit' to exit)")
        if description.strip().lower() in {"quit", "q", "exit"}:
            console.print("[dim]Goodbye.[/dim]")
            break

        run_task(description)


if __name__ == "__main__":
    main()
