"""PR Studio agent half: one tool that lets Hermes hand review findings back to the panel.

The tool only writes drafts to PR Studio's own data directory. It never calls GitHub:
posting a finding as a review comment is a separate click in the Desktop panel.
"""

import json

SCHEMA = {
    "name": "pr_studio_submit_findings",
    "description": (
        "Hand your code-review findings for ONE GitHub pull request to the user's PR Studio panel, "
        "where they appear as draft line comments the user can accept or dismiss. Use this at the end of "
        "a PR review that PR Studio asked for. It does not post anything to GitHub. Call it once per PR; "
        "a new call replaces the earlier review of that PR. Only use lines that exist in the PR diff."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "repo": {"type": "string", "description": "owner/name of the repository"},
            "number": {"type": "integer", "description": "pull request number"},
            "head_sha": {"type": "string", "description": "Full 40-character head commit SHA that you reviewed"},
            "summary": {"type": "string", "description": "Two or three plain sentences: what the PR does and your overall view"},
            "verdict": {
                "type": "string",
                "enum": ["clean", "issues", "risky"],
                "description": "clean = no findings; issues = fixable problems; risky = touches login, billing, data deletion, migrations or similar and needs a human's close look",
            },
            "findings": {
                "type": "array",
                "description": "Concrete problems only, at most 50. Empty when the verdict is clean.",
                "items": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "File path relative to the repository root"},
                        "line": {"type": "integer", "description": "Line number in the new file (or the old file when side is LEFT)"},
                        "side": {"type": "string", "enum": ["RIGHT", "LEFT"]},
                        "severity": {"type": "string", "enum": ["high", "medium", "low", "nit"]},
                        "body": {"type": "string", "description": "What is wrong, why, and the suggested fix, in plain words"},
                    },
                    "required": ["path", "line", "body"],
                },
            },
        },
        "required": ["repo", "number", "summary"],
    },
}


def submit_findings(args, **kwargs):  # noqa: ARG001 - Hermes passes context keywords we do not need
    try:
        from . import findings_store

        rec = findings_store.submit(
            args.get("repo"),
            args.get("number"),
            args.get("head_sha"),
            args.get("summary"),
            args.get("verdict"),
            args.get("findings"),
        )
    except ValueError as exc:
        return json.dumps({"error": str(exc)})
    except Exception as exc:  # a storage problem must not crash the agent turn
        return json.dumps({"error": f"could not save findings: {exc}"})
    return json.dumps(
        {
            "ok": True,
            "saved": len(rec["findings"]),
            "verdict": rec["verdict"],
            "note": "Drafts are now in the PR Studio panel. Nothing was posted to GitHub.",
        }
    )


def register(ctx):
    ctx.register_tool(
        name=SCHEMA["name"],
        toolset="pr_studio",
        schema=SCHEMA,
        handler=submit_findings,
        description="Send PR review findings to the PR Studio panel as drafts",
    )
