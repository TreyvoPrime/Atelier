# Accelerator V8 — Revision Intelligence candidate

## Why

Creator reported five Lakstin iterations consuming roughly 95% of a five-hour
Codex usage allowance even though most models had already been generated.
This is a reported allowance observation, not audited token/cost data or
elapsed CPU/render time. We do not know the breakdown. V8 targets repeated
AI context, unnecessary editing, failed revision loops and repeated review
work, complementing V4/V6 execution and V7 cold native performance.

Goal: complete five matched, accepted revisions within 20% of the same
allowance (roughly fivefold improvement). Not measured or guaranteed.
Never reduce final quality, erase canon, skip rights records, omit required
dependencies or falsely approve art to meet this target.

## Revision workflow (use for Lakstin now)

1. Keep the last accepted brief, assets, provenance manifest, stage and
   board immutable. Write private local files under build/; don't commit
   private materials. Read AGENTS/HANDOFF and relevant pinned checkpoints.
   Don't re-read unrelated repository trees on every iteration.
2. Define one clear revision objective, required record roots, unchanged
   canon/asset dependencies and operator-approved exact editable paths.
   Bundle coherent changes in one patch rather than repeated freeform edits.
3. Generate a context capsule. Send only its packet to the model, not the
   entire registry or diagnostic envelope. Default to a self-contained
   packet for fresh or unknown sessions. Acknowledgements are for receivers
   that actually possess the complete exact records; do not assume a model
   remembers them, or claim provider prompt-cache hits. The Python
   reconstruct function verifies exact receiver-held record hashes; if
   anything is missing, changed or over budget, supply the records or
   partition the task without dropping dependencies.
4. Ask for a bounded data patch, not a new implementation of an existing
   feature. The operator, not the generated model patch, determines the
   allowed paths. Preserve the original. Use the normal brief/plan validators,
   locked world fields, existing asset intake and review checks before
   running a candidate. Patches are generic scalar JSON edits, not scene
   semantic validation or native Blender editing. They do not add/remove
   objects, replace rigs or implement new artistic features. Escalate only
   when the actual requested change cannot be expressed through data.
5. Render the smallest representative existing review board needed for the
   task, using existing preview/native routes and preserving the approved
   final-quality settings. Compare same-sized old/new PNGs locally. Report
   the exact changed pixel count/bounding box and concise technical failures.
   Only request model visual review of the relevant comparison and necessary
   context; view full-resolution images, affected frames, other impacted
   shots and full native checks before accepting delivery. A local pixel
   difference is not an aesthetic judgment and does not prove that a change
   is correct or that unaffected shots are safe to skip.
6. Record each attempt and stop after acceptance, two failures with the
   same blocker, a repeated draft, or the explicit attempt/observed usage
   ceiling. Default maximum three attempts per objective; check gate before
   beginning another attempt. It is an advisory operator gate, not an
   automatic provider quota monitor. When stopped, report the precise
   blocker and retain valid previous work; no speculative rerendering or
   autonomous usage-limit workarounds.

## Commands

Registry: mapping of stable record IDs to {"data": JSON, "requires": [IDs]}.
Roots must cover every required record; author explicit dependencies for
canon, scene parameters, rights, source asset revisions, art direction and
review evidence as appropriate. A request file contains roots, task and
optional max_bytes (default 24000). Do not supply acknowledged unless the
receiving context actually has those exact records. Capsule counts canonical
JSON bytes; the pretty-printed file and provider prompt may be larger.

    .venv/Scripts/python -m production.accelerator_v8 capsule build/revision-registry.json build/capsule-request.json --out build/revision-packet.json
    .venv/Scripts/python -m production.accelerator_v8 pin build/current-brief.json

The patch request contains expected (canonical source digest from pin),
edits (1..32 entries with path, before, after), and allow_paths (exact
operator-authorized paths). Example for an existing brief field:

    {
      "expected": "REPLACE_WITH_PIN",
      "allow_paths": [["beats", 0, "override", "lens"]],
      "edits": [{"path": ["beats", 0, "override", "lens"], "before": 35, "after": 50}]
    }

Use actual current values; the example is not a recommendation to change
Lakstin's camera. The request is reviewed by the operator; the CLI does not
independently authenticate who authored the allowlist. An existing key/index
and exact current value/type are required. Protected identity, provenance,
locked fields, and other listed sensitive paths cannot be modified by this
route. No writes to the original source. Write a new draft next to the
original brief if relative asset recipe paths need to resolve there, and
keep local drafts private. Validate with the established cinema workflow.

    .venv/Scripts/python -m production.accelerator_v8 patch build/current-brief.json build/patch-request.json --out build/revised-brief.json
    .venv/Scripts/python -m production.accelerator_v8 image-delta build/old/shot-001.png build/new/shot-001.png --out build/pixel-delta.json

History is a JSON array of {draft_sha256, outcome, blocker} records, one per
attempt, outcome failed/needs_revision/accepted. Use a stable blocker ID for
the same failure. The operator enters the actual observed allowance
percentage only if available. Never infer it from byte or token counts.
For example, at 18% used with a chosen 20% stop ceiling:

    .venv/Scripts/python -m production.accelerator_v8 gate build/revision-history.json --max-attempts 3 --usage-ceiling 20 --observed-usage 18

No quota enforcement or reset-time prediction is implemented. Without an
observation, omit both usage flags. Keep history in the local workspace.

## Measured qualification

    .venv/Scripts/python -m unittest discover -s tests -p "test_accelerator_v8.py"
    .venv/Scripts/python -m benchmarks.accelerator_v8_benchmark

13 isolated tests passed, new modules compiled, and the CLI pin/patch
smoke test produced a new draft with the original source unchanged.
Synthetic five-revision benchmark with 120 unrelated records and 80
required asset-rights rows:

| Serialized context mode | Five-revision total |
|---|---:|
| Full registry each time | 2,066,085 bytes |
| Required records only (fresh receiver) | 55,435 bytes |
| Explicitly acknowledged exact unchanged records | 12,691 bytes |

Required-only traffic reduction: 97.32% versus the full synthetic registry.
Acknowledged delta traffic reduction: 77.11% versus required-only traffic
(and 99.39% versus full registry). Every required record was reconstructed
exactly in the benchmark. These are fixture-specific serialized byte
reductions, not measured prompt token, Codex allowance, billing, AI quality,
or native build/render reductions. Actual models may need additional context;
the receiving session may not retain bytes, so default to self-contained
packets. The synthetic comparison is not an estimate of Lakstin's current
prompt volume. No actual paid calls or new mandatory dependencies.

## Next real production test

On the same accepted Lakstin baseline and the same five revision objectives,
collect actual available usage observations and task receipts, including
failed attempts, rendering, review and corrections. Record token counts only
when provider reports them; otherwise unknown. Compare accepted outputs
and time using V4's economics ledger. Keep the existing native pipelines,
full regression and artistic approval gates. Measure provider allowance
separately from local render time and money. V8 has not been tested with
actual Codex sessions, creator's local Lakstin project or native Blender;
full repo regression and live production qualification remain pending.
