#!/usr/bin/env python3
"""Render a code-flowchart flow.json into a self-contained interactive HTML page."""
import argparse
import json
import subprocess
import sys
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
TYPES = {"entry", "method", "decision", "external", "success", "error"}
EDGE_KINDS = {"normal", "error", "async"}
EXCLUDE_ENTRY = ".flowcharts/"


def fail(msg):
    sys.exit(f"flow.json invalid: {msg}")


def validate(flow):
    nodes = flow.get("nodes")
    edges = flow.get("edges")
    if not isinstance(nodes, list) or not nodes:
        fail("'nodes' must be a non-empty list")
    if not isinstance(edges, list):
        fail("'edges' must be a list")
    ids = set()
    for n in nodes:
        nid = n.get("id")
        if not nid:
            fail(f"node without id: {n}")
        if nid in ids:
            fail(f"duplicate node id '{nid}'")
        ids.add(nid)
        if n.get("type") not in TYPES:
            fail(f"node '{nid}' has type '{n.get('type')}', expected one of {sorted(TYPES)}")
        if n["type"] == "method":
            if not n.get("class") or not n.get("method"):
                fail(f"method node '{nid}' needs 'class' and 'method'")
        elif not n.get("label"):
            fail(f"node '{nid}' needs a 'label'")
    for e in edges:
        for end in ("from", "to"):
            if e.get(end) not in ids:
                fail(f"edge {e} references unknown node '{e.get(end)}'")
        if e.get("kind", "normal") not in EDGE_KINDS:
            fail(f"edge {e} has kind '{e.get('kind')}', expected one of {sorted(EDGE_KINDS)}")


def git_exclude(start):
    """Add .flowcharts/ to the repo's local .git/info/exclude (never committed, invisible to git status)."""
    try:
        path = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                              cwd=start, capture_output=True, text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return
    exclude = Path(path) / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    existing = exclude.read_text().splitlines() if exclude.exists() else []
    if EXCLUDE_ENTRY not in existing:
        with exclude.open("a") as f:
            if existing and existing[-1] != "":
                f.write("\n")
            f.write(EXCLUDE_ENTRY + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("flow", type=Path)
    parser.add_argument("--ide", choices=["idea", "vscode"], default="idea")
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()

    flow = json.loads(args.flow.read_text())
    validate(flow)
    flow["ide"] = args.ide

    data = json.dumps(flow).replace("</", "<\\/")
    html = (HERE / "template.html").read_text()
    html = html.replace("/*__FLOW_DATA__*/null", data).replace("__TITLE__", flow.get("title", "Flowchart").replace("<", "&lt;"))

    out = args.flow.with_suffix(".html")
    out.write_text(html)
    git_exclude(args.flow.resolve().parent)
    print(out.resolve())
    if not args.no_open:
        webbrowser.open(out.resolve().as_uri())


if __name__ == "__main__":
    main()
