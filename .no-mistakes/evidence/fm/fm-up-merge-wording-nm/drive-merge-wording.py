"""Exercise public brief/promotion CLIs with disposable synthetic home records.

Oracle: the requested merge-handoff contract. Workers must retain push guards,
decline self-merging, and report the PR URL plus merge request to firstmate.
Local-only must retain its no-remote/no-PR contract. These are generated public
instruction contracts, not assertions over implementation source.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path.cwd()
EVIDENCE = Path(__file__).parent
LAB = Path(tempfile.mkdtemp(prefix=".live-merge-wording-", dir=ROOT))
HOME = LAB / "home"
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("FM_", "FMX_"))}
ENV["FM_HOME"] = str(HOME)
LOG = []
RESULTS = []
HANDOFF = "Never merge a PR yourself. If instructed to merge, report done with the PR URL and note the merge request for firstmate."


def run(*args):
    result = subprocess.run(args, cwd=ROOT, env=ENV, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            timeout=40)
    LOG.append("$ " + " ".join(args) + "\n" + result.stdout +
               f"[exit {result.returncode}]\n")
    if result.returncode:
        raise RuntimeError(LOG[-1])
    return result.stdout


def keep(path, name):
    text = path.read_text()
    (EVIDENCE / name).write_text(text)
    return text


def safety_rule(text):
    return next(line for line in text.splitlines() if line.startswith("1. Never push"))


def verify_ship(text, mode, task, base=None):
    rule = safety_rule(text)
    assert HANDOFF in rule, rule
    target = (f"the base branch `{base}` or the default branch" if base else
              "the default branch")
    assert f"Never push to {target}" in rule, rule
    if mode == "direct-PR":
        assert f"push only your `fix/{task}` branch" in rule, rule
    assert f"Delivery contract: mode={mode}" in text
    LOG.append("Generated safety rule: " + rule + "\n")


def verify_local(text, task):
    rule = safety_rule(text)
    assert "Never push to any remote and never open a PR." in rule, rule
    assert f"Work only on your `fix/{task}` branch" in rule, rule
    assert "firstmate handles the merge into local `main`." in rule, rule
    assert HANDOFF not in text
    LOG.append("Generated local-only rule: " + rule + "\n")


try:
    run("bin/fm-lab-home.sh", "create", str(HOME))
    for mode in ("no-mistakes", "direct-PR"):
        for base in (None, "release/next"):
            task = "fresh-" + mode + ("-base" if base else "")
            args = ["bin/fm-brief.sh", task, "synthetic-project", "--mode", mode,
                    "--branch-prefix", "fix/"]
            if base:
                args += ["--base-branch", base]
            run(*args)
            text = keep(HOME / "data" / task / "brief.md", task + ".md")
            verify_ship(text, mode, task, base)
    RESULTS.append({"name": "Generate PR-based ship briefs with default and named base branches", "result": "pass"})

    for mode in ("no-mistakes", "direct-PR", "local-only"):
        task = "promoted-" + mode
        run("bin/fm-brief.sh", task, "synthetic-project", "--scout")
        brief = HOME / "data" / task / "brief.md"
        brief.write_text(brief.read_text().replace("{TASK}", "Finish the change and merge the pull request.")
                         .replace("{FIRSTMATE_SPEC}", "Investigate the requested change."))
        assert "Never push to any remote and never open a PR" in brief.read_text()
        # A synthetic recorded scout is sufficient for the promotion command's
        # public input. No endpoint, model, forge, or backend is substituted.
        meta = HOME / "state" / (task + ".meta")
        meta.write_text("kind=scout\nharness=codex\n")
        run("bin/fm-promote.sh", task, "--mode", mode, "--yolo", "on",
            "--branch-prefix", "fix/")
        instructions = keep(HOME / "data" / task / "ship-instructions.md", task + "-instructions.md")
        persisted = keep(brief, task + "-persisted-brief.md")
        state = keep(meta, task + "-state.txt")
        assert "kind=ship\n" in state and f"mode={mode}\n" in state and "yolo=on\n" in state
        current = persisted.split("# Current delivery mode contract", 1)[1]
        assert "supersedes every earlier brief instruction about delivery mode" in current
        assert "Finish the change and merge the pull request." in persisted
        if mode == "local-only":
            verify_local(instructions, task)
            verify_local(current, task)
        else:
            verify_ship(instructions, mode, task)
            verify_ship(current, mode, task)
        assert safety_rule(instructions) == safety_rule(current)
    RESULTS.append({"name": "Promote synthetic scouts with merge requests and yolo enabled while retaining worker handoff rules", "result": "pass"})

    task = "fresh-local-only"
    run("bin/fm-brief.sh", task, "synthetic-project", "--mode", "local-only",
        "--branch-prefix", "fix/")
    text = keep(HOME / "data" / task / "brief.md", task + ".md")
    verify_local(text, task)
    RESULTS.append({"name": "Generate a local-only brief without introducing PR delivery instructions", "result": "pass"})
finally:
    shutil.rmtree(LAB)
    LOG.append(f"Removed disposable lab: {LAB}\n")
    (EVIDENCE / "cli-transcript.txt").write_text("\n".join(LOG))
    (EVIDENCE / "scenario-results.json").write_text(json.dumps(RESULTS, indent=2) + "\n")

print(json.dumps(RESULTS, indent=2))
