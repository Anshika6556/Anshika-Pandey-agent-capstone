"""Shared configuration; importing this module does not require cloud credentials."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b")
BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
NUM_CTX = 8192
RECURSION_LIMIT = 6
DATASET_NAME = "repopilot-bug-triage-v1"

def make_model():
    from langchain_ollama import ChatOllama
    return ChatOllama(model=MODEL, base_url=BASE_URL, num_ctx=NUM_CTX,
                      temperature=0, format="json", reasoning=False, num_predict=700)

def langfuse_enabled():
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))

def get_langfuse():
    from langfuse import get_client
    if not langfuse_enabled():
        raise RuntimeError("Set LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY in .env")
    return get_client()

def run_config(session_id, tags=None, callback=None):
    config = {"recursion_limit": RECURSION_LIMIT,
              "tags": ["repopilot", "agent", *(tags or [])],
              "metadata": {"langfuse_session_id": session_id,
                           "langfuse_tags": ["repopilot", *(tags or [])],
                           "model": MODEL, "prompt_version": "v1"}}
    if callback is None and langfuse_enabled():
        from langfuse.langchain import CallbackHandler
        callback = CallbackHandler()
    if callback is not None and callback is not False:
        config["callbacks"] = [callback]
    return config

def default_repo():
    from scripts.seed_repo import seed
    configured = os.getenv("REPO_PATH", "").strip()
    return Path(configured).expanduser().resolve() if configured else seed()
