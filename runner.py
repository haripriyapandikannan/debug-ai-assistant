import os
import subprocess
import sys
import tempfile


def norm(text):
    """Ignore trailing spaces and blank lines at the end when comparing outputs."""
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def run_python(code, stdin="", timeout=5):
    """Run student code in a separate process with a time limit.
    NOTE: this is not a full sandbox. Before public deployment, run it inside Docker."""
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "main.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(code)
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        try:
            p = subprocess.run(
                [sys.executable, path], input=stdin, capture_output=True,
                text=True, encoding="utf-8", timeout=timeout, cwd=d, env=env,
            )
            return {"ok": p.returncode == 0, "output": p.stdout[:5000], "error": p.stderr[-2000:]}
        except subprocess.TimeoutExpired:
            return {"ok": False, "output": "", "error": f"Time limit exceeded ({timeout}s). Check for an infinite loop."}
