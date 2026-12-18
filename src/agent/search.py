"""Bounded, read-only search of tracked source files; never executes repository code."""
import ast
import re
import subprocess
from pathlib import Path

SUFFIXES = {".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs", ".cs", ".rb", ".php"}
STOP = {"the", "and", "with", "from", "when", "that", "this", "have", "does", "not", "are", "for", "after", "before", "user", "users", "bug", "report"}

def words(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return {w.lower() for w in re.findall(r"[A-Za-z0-9]+", text) if len(w) > 2 and w.lower() not in STOP}

def git_root(repo_path):
    repo = Path(repo_path).expanduser().resolve(strict=True)
    if not repo.is_dir() or not (repo / ".git").exists():
        raise ValueError("Choose a local Git repository root (must contain .git).")
    return repo

def source_files(root):
    output = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], check=True,
                        stdin=subprocess.DEVNULL,
                        capture_output=True, timeout=15).stdout
    for raw in output.decode("utf-8", errors="replace").split("\0")[:10000]:
        if not raw:
            continue
        p = root / raw
        if p.suffix.lower() not in SUFFIXES or p.is_symlink():
            continue
        try:
            resolved = p.resolve(strict=True)
            if not resolved.is_relative_to(root) or not resolved.is_file() or resolved.stat().st_size > 150_000:
                continue
            yield raw, resolved.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

def blocks(path, text):
    lines = text.splitlines()
    if path.endswith(".py"):
        try:
            tree = ast.parse(text)
            for n in ast.walk(tree):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    start = n.lineno
                    yield n.name, start, "\n".join(lines[start-1:min(n.end_lineno or start, start+19)])
            return
        except SyntaxError:
            pass
    # Other languages: bounded windows around likely declaration lines.
    for i, line in enumerate(lines):
        m = re.search(r"\b(?:function|def|func|fn|class)\s+(\w+)|\b(\w+)\s*\([^;]*\)\s*\{", line)
        if m:
            yield m.group(1) or m.group(2), i+1, "\n".join(lines[i:i+15])
    if lines:
        yield Path(path).stem, 1, "\n".join(lines[:15])

def search_code(repo_path, query, broad=False, limit=5):
    root = git_root(repo_path)
    query = query[:1500].strip()
    terms = words(query)
    hits = []
    for path, text in source_files(root):
        for symbol, line, excerpt in blocks(path, text):
            if not broad:
                if symbol.lower() != query.lower():
                    continue
                score = 100
            else:
                name_terms = words(path + " " + symbol)
                content_terms = words(excerpt)
                score = 5 * len(terms & name_terms) + 2 * len(terms & content_terms)
                if not score:
                    continue
            hits.append({"path": path.replace("\\", "/"), "line": line, "symbol": symbol,
                         "excerpt": excerpt[:900], "score": score})
    return sorted(hits, key=lambda x: (-x["score"], x["path"], x["line"]))[:max(1, min(limit, 6))]
