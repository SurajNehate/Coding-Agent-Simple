"""AI Coding Agent CLI interface."""

import os
import asyncio
import subprocess
import sys
import typer

from src.interfaces.common.bootstrap import create_container

container = create_container()

app = typer.Typer(
    name="coding-agent",
    help="AI Coding Agent - CLI interface",
)


@app.command()
def run(
    task: str = typer.Argument(..., help="The coding task to execute"),
    path: str = typer.Option(".", help="Project directory"),
    provider: str = typer.Option("openai", help="LLM provider"),
    max_iters: int = typer.Option(10, help="Maximum agent iterations"),
    use_rag: bool = typer.Option(False, help="Enable RAG context"),
    stream: bool = typer.Option(False, "--stream", help="Stream response chunks to stdout"),
):
    """Run the agent on a coding task."""
    target_dir = os.path.abspath(path)
    if not os.path.exists(target_dir):
        typer.echo(f"ERROR: Directory not found: {target_dir}")
        raise typer.Exit(code=1)

    typer.echo(f"Task: '{task}' in '{target_dir}'")
    typer.echo(f"Provider: {provider} | Max iterations: {max_iters}")

    prev_dir = os.getcwd()
    os.chdir(target_dir)
    try:
        params = container.resolve_task_params(
            task=task,
            provider=provider,
            max_iters=max_iters,
            use_rag=use_rag,
        )
        if stream:
            if os.getenv("ENABLE_STREAMING", "false").lower() != "true":
                typer.echo("ERROR: Streaming disabled. Set ENABLE_STREAMING=true.")
                raise typer.Exit(code=1)
            asyncio.run(
                _run_streaming_task(
                    task=params.task,
                    provider=params.provider,
                    max_iters=params.max_iters,
                    use_rag=params.use_rag,
                )
            )
            return
        result = container.run_task(params)
        typer.echo("\n=== RESPONSE ===")
        typer.echo(result.response or "(no response)")
        typer.echo("\n=== STATS ===")
        typer.echo(f"Duration: {result.duration_sec:.2f}s")
        typer.echo(
            f"Tokens: {result.token_usage.get('total_tokens', 0)} "
            f"({result.token_usage.get('llm_calls', 0)} calls)"
        )
        typer.echo(f"Tool calls: {result.tool_calls}")
    except Exception as e:
        typer.echo(f"ERROR: {e}")
        raise typer.Exit(code=1)
    finally:
        os.chdir(prev_dir)


async def _run_streaming_task(task: str, provider: str, max_iters: int, use_rag: bool):
    typer.echo("\n=== STREAM ===")
    final_text = ""
    final_usage = {}
    async for chunk in container.astream_agent_task(
        task=task,
        provider=provider,
        max_iters=max_iters,
        use_rag=use_rag,
    ):
        if chunk.type == "token" and chunk.content:
            final_text += chunk.content
            typer.echo(chunk.content, nl=False)
        if chunk.type == "done":
            final_usage = chunk.token_usage or {}
    typer.echo("")
    typer.echo("\n=== STATS ===")
    typer.echo(
        f"Tokens: {final_usage.get('total_tokens', 0)} "
        f"({final_usage.get('llm_calls', 0)} calls)"
    )


@app.command()
def ui():
    """Launch the Streamlit UI."""
    ui_path = os.path.join(os.path.dirname(__file__), "..", "ui", "app.py")
    ui_path = os.path.abspath(ui_path)
    typer.echo("Launching Streamlit UI...")
    subprocess.run([sys.executable, "-m", "streamlit", "run", ui_path, "--server.headless", "true"])


@app.command()
def init_rag(
    docs_dir: str = typer.Option("data/documents", help="Directory containing documents"),
):
    """Initialize RAG with documents."""
    typer.echo(f"Initializing RAG from: {docs_dir}")
    if not os.path.exists(docs_dir):
        typer.echo(f"ERROR: Directory not found: {docs_dir}")
        raise typer.Exit(code=1)

    try:
        result = container.init_rag_documents(docs_dir)
        typer.echo(f"Loaded {result['docs_loaded']} documents")
        typer.echo(f"Added {result['chunks_added']} chunks to vector store")
        typer.echo(f"Total chunks: {result['stats'].get('document_count', 0)}")
    except Exception as e:
        typer.echo(f"ERROR: {e}")
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
