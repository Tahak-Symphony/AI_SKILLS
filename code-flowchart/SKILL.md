---
name: code-flowchart
description: Draw an interactive flowchart of a code flow, from request (or event) to response, as a top-down state machine whose blocks are the meaningful methods (Class + method), with hover details explaining each block's logic. Use when the user asks to "flowchart", "draw the flow", "diagram the call flow", or "show how X works from request to response" for code in the current repo.
---

# Code flowchart

Trace a code path and render it as an interactive HTML flowchart (Cytoscape.js + dagre, top-down).
Hovering a block shows what it does; clicking it pins the details and offers an "Open in IDE" link.

## 1. Find the entry point
The user may give a URL (`POST /v1/bookmarks`), a `Class#method`, or a plain description.
Find the real entry: REST controller method, Kafka/queue listener, scheduled job, gRPC handler, CLI command.
If several match, ask which one.

**One flow per file.** When the user asks for several flows (e.g. "add and delete", "create, update and remove"), make a separate flow.json and HTML for each, named after the flow (`bookmark-add.json`, `bookmark-delete.json`).
Combine flows into one chart only when the user explicitly asks for that ("in one chart", "combined", "side by side").

## 2. Trace the flow
Read the code: do not guess. Follow calls from the entry down to the system boundaries.

**Becomes a block:**
- Public methods along the path.
- Private methods with real logic: validation, branching, entitlement and permission checks, important transformations, retries, fallbacks.

**Skipped (folded into the caller's summary):**
- Getters and setters, trivial mappers and converters, logging, builders, `Optional` or null wrappers, one-line delegations.

**Branches:** every meaningful `if`, switch, cache hit or miss, early return, or `throw` becomes either a `decision` node or a labelled edge.
Follow each exception to where it is turned into a response (exception mapper, `@ExceptionHandler`, filter), and end it on an `error` terminal with the real status.

**Boundaries:** calls to MongoDB, Redis, Kafka, Bigtable/HBase, HTTP clients or other services become `external` nodes. Do not trace into library code.
Trace down to these boundaries by default; stop earlier only if the user asks for a shallower view.

Aim for 8–30 blocks. If the flow is bigger, keep the main path, collapse side paths into one block, and tell the user what you collapsed.

## 3. Write flow.json
Path: `<git root>/.flowcharts/<kebab-name>.json` (outside a git repo: `~/.claude/flowcharts/<kebab-name>.json`).

```json
{
  "title": "Create bookmark — POST /v1/bookmarks",
  "description": "One or two sentences on what this flow does overall.",
  "repoRoot": "/abs/path/to/repo",
  "nodes": [
    {
      "id": "req",
      "type": "entry",
      "label": "POST /v1/bookmarks",
      "summary": ["Authenticated by session token filter"]
    },
    {
      "id": "ctrl",
      "type": "method",
      "layer": "web",
      "class": "BookmarksController",
      "method": "createBookmark",
      "signature": "Response createBookmark(SessionContext ctx, BookmarkRequest body)",
      "file": "maestro-web/src/main/java/.../BookmarksController.java",
      "line": 87,
      "summary": ["Validates the body", "Delegates to BookmarkService"],
      "sideEffects": [],
      "throws": ["BadRequestException → 400"]
    },
    { "id": "isEdited", "type": "decision", "label": "message edited?" },
    { "id": "mongo", "type": "external", "label": "Mongo: bookmarks", "summary": ["upsert by (userId, messageId)"] },
    { "id": "ok", "type": "success", "label": "200 OK" },
    { "id": "bad", "type": "error", "label": "400 Bad Request" }
  ],
  "edges": [
    { "from": "req", "to": "ctrl" },
    { "from": "ctrl", "to": "bad", "label": "invalid body", "kind": "error" },
    { "from": "isEdited", "to": "mongo", "label": "yes" },
    { "from": "svc", "to": "kafka", "label": "publish", "kind": "async" }
  ]
}
```

Field rules:
- `type`: `entry` | `method` | `decision` | `external` | `success` | `error`.
- `method` nodes need `class` and `method`; `label` is optional for them. Other types need `label`.
- `layer` (method nodes): `web` | `service` | `data` | `other`. It sets the block's colour.
- `file` is relative to `repoRoot`; `line` is the method's declaration line. Check both.
- `summary`: 2–5 short bullets on what the block *does* (business logic), not a restated name.
- `sideEffects`: DB reads and writes, cache reads and writes, events published, outbound calls.
- `throws`: `"ExceptionType → status or effect"`.
- `edges[].kind`: `normal` (default) | `error` | `async`. Add a `label` for any edge that is a branch.
- Ids must be unique; every edge endpoint must exist.

## 4. Render and open
```bash
python3 ~/.claude/skills/code-flowchart/render.py <git root>/.flowcharts/<kebab-name>.json
```
The script:
- validates the JSON,
- writes `<kebab-name>.html` next to it,
- adds `.flowcharts/` to `.git/info/exclude` (local ignore list, so nothing appears in `git status` and `.gitignore` is untouched),
- opens the page in the browser (pass `--no-open` to skip).

IDE links default to IntelliJ (`idea://`). Pass `--ide vscode` for VS Code.

## 5. Reply
Give each HTML path (one per flow), a 3–6 line summary per flow of the flow (main path plus notable branches), and anything you collapsed or could not resolve, such as dynamic dispatch, reflection or config-driven beans.
