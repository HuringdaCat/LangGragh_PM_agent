#!/usr/bin/env bash
# =============================================================
# AI PM Agent System — Environment Setup
# Mac Studio (Apple Silicon) · Python 3.11+ · Ollama assumed installed
# Run once: bash setup_env.sh
# =============================================================

set -euo pipefail

PYTHON=${PYTHON:-python3.11}
VENV_DIR="$HOME/.venvs/ai-pm-agent"

echo "==> Creating virtual environment at $VENV_DIR"
$PYTHON -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"

echo "==> Upgrading pip + wheel"
pip install --upgrade pip wheel

echo "==> Installing core orchestration stack"
pip install \
  langgraph==0.2.* \
  langgraph-checkpoint-sqlite==3.* \
  langchain-core==0.3.* \
  langchain-community==0.3.* \
  langchain-ollama==0.2.*        # Ollama provider for LangChain/LangGraph

echo "==> Installing optional API providers (comment out what you don't need)"
pip install \
  langchain-anthropic==0.3.*     # Claude via API
  # langchain-openai==0.2.*      # GPT-4o via API

echo "==> Installing memory & state backends"
pip install \
  chromadb==0.5.*                # Local vector store for semantic memory
  # sentence-transformers==3.*   # Local embeddings (heavy; skip if using Ollama embeddings)

echo "==> Installing utilities"
pip install \
  pydantic==2.*                  # State schema validation
  python-dotenv                  # .env loader for API keys
  rich                           # Pretty CLI output
  httpx                          # Async HTTP (for Ollama health checks)

echo "==> Pulling recommended Ollama models"
# mistral-nemo is excellent for agentic tasks on Apple Silicon (12B, fast)
# qwen2.5:14b is great for code + structured output
ollama pull mistral-nemo
ollama pull qwen2.5:14b

echo ""
echo "==> Done! Activate with:"
echo "    source $VENV_DIR/bin/activate"
echo ""
echo "==> Copy .env.example to .env and fill in any API keys you need."
