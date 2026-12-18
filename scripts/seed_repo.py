"""Recreate the original, synthetic Git repository without nesting .git in delivery."""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/sample_repo"
DEST = ROOT / "data/demo_workspace"

def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True, timeout=30).stdout.strip()

def seed():
    if DEST.exists():
        if not (DEST / ".git").is_dir():
            raise RuntimeError(f"{DEST} exists but is not the seeded repository; move it away.")
        return DEST
    DEST.mkdir(parents=True)
    try:
        baseline = json.loads((ROOT / "data/baseline.json").read_text())
        for name, source in baseline.items():
            path = DEST / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")
        git(DEST, "init")
        git(DEST, "config", "user.name", "RepoPilot Fixture")
        git(DEST, "config", "user.email", "fixture@example.invalid")
        git(DEST, "config", "commit.gpgsign", "false")
        git(DEST, "add", ".")
        git(DEST, "commit", "-m", "Initial shop service modules")
        for domain in sorted((SOURCE / "shop").iterdir()):
            if not domain.is_dir():
                continue
            for path in domain.glob("*.py"):
                shutil.copyfile(path, DEST / path.relative_to(SOURCE))
            git(DEST, "add", f"shop/{domain.name}")
            git(DEST, "commit", "-m", f"Revise {domain.name} business rules")
    except Exception:
        # Only remove the directory this invocation created.
        shutil.rmtree(DEST)
        raise
    return DEST

if __name__ == "__main__":
    print(seed())
