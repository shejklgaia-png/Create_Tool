"""Run shared SERA knowledge commands from a verified current checkout."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

CANONICAL = "https://github.com/shejklgaia-png/SERA_knowledge.git"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--knowledge-root", required=True, type=Path)
    p.add_argument("args", nargs=argparse.REMAINDER)
    a = p.parse_args()
    root = a.knowledge_root.resolve()
    args = a.args[1:] if a.args[:1] == ["--"] else a.args
    if not args or args[0] not in ("search", "index", "synthesis", "feedback", "analytics", "usage-log", "decision", "production-learning"):
        p.error("supply a knowledge command after --")
    if not (root / "tools/knowledge.py").is_file():
        p.error("SERA_knowledge CLI missing")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args],
                                       text=True, timeout=30).strip()
    try:
        if Path(git("rev-parse", "--show-toplevel")).resolve() != root:
            p.error("knowledge root must be the checkout root")
        head = git("rev-parse", "HEAD")
        remote = git("ls-remote", CANONICAL, "refs/heads/main").split()
        if len(remote) != 2 or remote[1] != "refs/heads/main" or remote[0] != head:
            p.error("knowledge checkout is stale or main could not be verified; update it first")
        if git("status", "--porcelain", "--untracked-files=all"):
            p.error("knowledge checkout must be clean")
        path = {"analytics":"tools/analytics.py","usage-log":"tools/usage_log.py","decision":"tools/decision.py","production-learning":"tools/production_learning.py"}.get(args[0],"tools/knowledge.py")
        if git("ls-files", "--error-unmatch", path) != path:
            p.error("knowledge CLI is not tracked")
    except (OSError, subprocess.SubprocessError) as e:
        p.error(f"latest main verification failed: {e}")
    # Prevent overriding the verified data root via forwarded arguments.
    if any(x == "--root" or x.startswith("--root=") for x in args):
        p.error("root overrides are not supported")
    forwarded=args[1:] if args[0] in ("analytics","usage-log","decision","production-learning") else args
    return subprocess.call([sys.executable, str(root/path), *forwarded],
                           cwd=str(root), env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))

if __name__ == "__main__":
    sys.exit(main())
