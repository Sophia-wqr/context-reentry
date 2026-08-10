---
name: context-checkpoint
description: Render reusable stage results from long AI conversations into a scrollable, responsive HTML checkpoint page plus searchable workspace Markdown and JSON. Use when the user asks to checkpoint, save current progress, visualize a stage result, turn a long conversation into a comparison table, mind map, chart, evidence chain, source table, or multi-section result page, preserve context before an interruption, or resume prior work. Also use after a meaningful verified milestone when the user explicitly wants a reusable visual artifact. Do not use for ordinary short summaries that have no visualization or persistence intent.
---

# Context Checkpoint

Turn one reusable stage result into one self-explanatory, scrollable HTML page. Treat the page shown or linked in chat as the primary product and the workspace Markdown note as its searchable, recoverable sidecar.

## Workflow

1. Identify one checkpoint-worthy result. Prefer a conclusion, taxonomy, comparison, structure, decision, or completed artifact that will matter after the conversation is interrupted. Keep one central conclusion, but use several coordinated sections when they help recover it.
2. Read [checkpoint-spec.md](references/checkpoint-spec.md). Select the result type and its matching page sections, then create a valid JSON spec in the current workspace's `work/` directory.
3. Preserve the distinction between facts, inferences, open questions, and next actions. Never invent counts, evidence, source turns, or completion status.
4. Resolve the output root inside the current workspace. Pass `--output-root` when the user names a folder; otherwise the renderer writes to `./outputs/Context/<project>/`. Never auto-discover or write to Obsidian or another external note app.
5. Run the HTML renderer:

   ```bash
   python3 <skill-dir>/scripts/render_checkpoint_html.py \
     --input <checkpoint.json>
   ```

   Add `--output-root <workspace-output-folder>` when a specific workspace path is required. Add `--fragment-output <thread-visualization-folder>/<slug>.html` only when Codex can show inline HTML in the conversation.
6. Inspect the generated page at desktop and narrow widths. Check wrapping, table overflow, interactions, source links, evidence/product separation, and keyboard focus before delivery.
7. Show the HTML inline when the client supports it; otherwise link the standalone HTML file. Follow it with only the core conclusion, evidence boundary, and next action.
8. Link the generated Markdown note. Mention the JSON spec only when the user needs to regenerate or edit the page.

## Visual routing

| Result shape | `visual_type` | Default HTML sections |
| --- | --- | --- |
| Numerical overview | `data-overview` | Summary metrics when supplied, paired charts, optional detail table |
| Comparable sources converging into one conclusion | `comparison-matrix` | Comparison table, evidence chain, boundary and source table |
| Ordered conceptual skeleton | `structure-map` | Role/formula strip, vertical process, pivot and next action |
| Current working state | `decision-checkpoint` | Confirmed/evidence/open sections, recovery cue and next actions |

Prefer `decision-checkpoint` when no data chart or ordered structure is justified. Add optional `blocks` only when the checkpoint has real supporting detail. Do not turn prose into an arbitrary chart or add dashboard filler.

## Output contract

Create these files beneath the selected output root:

```text
pages/<checkpoint-id>-<slug>.html
checkpoints/<checkpoint-id>-<slug>.md
specs/<checkpoint-id>-<slug>.json
```

The HTML must be a self-contained, responsive page that works offline and remains useful as a long scroll. The Markdown note must link the page, record the evidence boundary and source metadata, and remain useful without opening the page. Generate a PNG only when the user explicitly asks for a static export, using the legacy renderer.

## Content limits

- Keep one page to one central conclusion and 2–5 purposeful sections.
- Use at most 8 data points per chart, 4 comparison rows, 8 structure steps, or 6 bullets per decision section.
- Shorten labels before shrinking type. Put long abstracts and exhaustive detail in the Markdown sidecar or a detail table.
- Highlight one structural pivot or decisive result, not every item.
- Use the same checkpoint ID in the HTML, Markdown, and JSON.
- Add interaction only when it clarifies the answer, such as toggling research findings versus product implications. The first view must already be complete.

## Resources

- Use [render_checkpoint_html.py](scripts/render_checkpoint_html.py) for deterministic HTML, Markdown, and JSON output.
- Use [render_checkpoint.py](scripts/render_checkpoint.py) only for an explicitly requested static PNG export.
- Read [checkpoint-spec.md](references/checkpoint-spec.md) for schemas, routing details, and examples.
- Load [context-paper.json](assets/context-paper.json) only when changing the shared visual tokens.
