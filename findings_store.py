"""Review findings that Hermes hands to PR Studio, kept as drafts until you act on them.

The agent calls the `pr_studio_submit_findings` tool (see __init__.py); the Desktop
panel reads the same file through dashboard/plugin_api.py. Nothing here talks to
GitHub: findings are suggestions, and only a click in the panel can post them.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

PLUGIN_NAME = "hermes-pr-studio"
VERDICTS = ("clean", "issues", "risky")
SEVERITIES = ("high", "medium", "low", "nit")
SIDES = ("RIGHT", "LEFT")
MAX_PRS = 200
MAX_FINDINGS = 50
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
PATH_RE = re.compile(r"^[\w@+. /-]{1,300}$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")

_lock = threading.Lock()


@contextlib.contextmanager
def _locked():
    """Serialise writers: a thread lock plus a file lock, since the agent tool and the
    panel's API run as separate module copies that share one findings file."""
    with _lock:
        try:
            import fcntl
        except ImportError:  # Windows: thread lock only, writes are still atomic replaces
            yield
            return
        with open(_data_dir() / ".lock", "w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)


def _data_dir() -> Path:
    override = os.environ.get("PR_STUDIO_DATA_DIR")
    if override:
        path = Path(override)
    else:
        from plugins.plugin_storage import plugin_data_dir  # documented plugin storage API

        path = Path(plugin_data_dir(PLUGIN_NAME))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _file() -> Path:
    return _data_dir() / "findings.json"


def _load() -> dict[str, Any]:
    try:
        data = json.loads(_file().read_text())
    except (FileNotFoundError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(data: dict[str, Any]) -> None:
    target = _file()
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".findings-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as fh:
            json.dump(data, fh)
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def key_for(repo: str, number: int) -> str:
    return f"{repo}#{number}"


def _text(value: Any, limit: int, field: str, required: bool = False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    value = value.strip()
    if required and not value:
        raise ValueError(f"{field} is required")
    if len(value) > limit:
        raise ValueError(f"{field} is too long (max {limit} characters)")
    return value


def _finding(raw: Any, index: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError(f"finding {index + 1} must be an object")
    path = _text(raw.get("path"), 300, "path", required=True)
    if not PATH_RE.match(path) or path.startswith("/") or ".." in path.split("/"):
        raise ValueError(f"finding {index + 1}: path must be a relative file path")
    line = raw.get("line")
    if isinstance(line, bool) or not isinstance(line, int) or not 1 <= line <= 1_000_000:
        raise ValueError(f"finding {index + 1}: line must be a positive integer")
    severity = raw.get("severity", "medium")
    if severity not in SEVERITIES:
        raise ValueError(f"finding {index + 1}: severity must be one of {', '.join(SEVERITIES)}")
    side = raw.get("side", "RIGHT")
    if side not in SIDES:
        raise ValueError(f"finding {index + 1}: side must be RIGHT or LEFT")
    body = _text(raw.get("body"), 2000, "body", required=True)
    return {"id": f"f{index + 1}", "path": path, "line": line, "side": side, "severity": severity, "body": body}


def submit(repo: Any, number: Any, head_sha: Any, summary: Any, verdict: Any, findings: Any) -> dict[str, Any]:
    """Validate and store one review. Replaces any earlier review of the same PR."""
    if not isinstance(repo, str) or not REPO_RE.match(repo):
        raise ValueError("repo must look like owner/name")
    if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= 10_000_000:
        raise ValueError("number must be a positive integer")
    head = (head_sha or "").strip().lower() if isinstance(head_sha, str) else ""
    if head and not SHA_RE.match(head):
        raise ValueError("head_sha must be the full 40-character commit SHA")
    items = findings if findings is not None else []
    if not isinstance(items, list) or len(items) > MAX_FINDINGS:
        raise ValueError(f"findings must be a list of at most {MAX_FINDINGS}")
    clean = [_finding(f, i) for i, f in enumerate(items)]
    if verdict is None:
        verdict = "issues" if clean else "clean"
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {', '.join(VERDICTS)}")
    if verdict == "clean" and clean:
        raise ValueError("a clean verdict cannot come with findings")
    if verdict != "clean" and not clean:
        raise ValueError("an issues or risky verdict needs at least one finding")
    record = {
        "repo": repo,
        "number": number,
        "head": head,
        "summary": _text(summary, 2000, "summary"),
        "verdict": verdict,
        "at": int(time.time()),
        "findings": clean,
    }
    with _locked():
        data = _load()
        data[key_for(repo, number)] = record
        if len(data) > MAX_PRS:
            oldest = sorted(data, key=lambda k: data[k].get("at", 0))[: len(data) - MAX_PRS]
            for k in oldest:
                del data[k]
        _save(data)
    return record


def get(repo: str, number: int) -> dict[str, Any] | None:
    return _load().get(key_for(repo, number))


def summary() -> dict[str, dict[str, Any]]:
    """Small per-PR digest for the inbox badges."""
    out = {}
    for key, rec in _load().items():
        findings = rec.get("findings", [])
        out[key] = {
            "verdict": rec.get("verdict"),
            "count": len(findings),
            "high": sum(1 for f in findings if f.get("severity") == "high"),
            "head": rec.get("head", ""),
            "at": rec.get("at", 0),
        }
    return out


def dismiss(repo: str, number: int, ids: list[str] | None) -> dict[str, Any] | None:
    """Drop the given findings, or the whole review when ids is None."""
    with _locked():
        data = _load()
        key = key_for(repo, number)
        rec = data.get(key)
        if rec is None:
            return None
        if ids is None:
            del data[key]
            _save(data)
            return None
        drop = set(ids)
        rec["findings"] = [f for f in rec.get("findings", []) if f.get("id") not in drop]
        if not rec["findings"] and rec.get("verdict") != "clean":
            del data[key]
            _save(data)
            return None
        _save(data)
        return rec
