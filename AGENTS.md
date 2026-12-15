# Working on Atelier

Start with HANDOFF.md, then read ARCHITECTURE.md, PROGRESS.md and the files relevant to the current assignment. Update both documents when a decision, limitation or verified result changes. Keep each change small enough to judge in a still frame.

- Build on stock Blender and documented import operators. Keep franchise-specific IDs, bind names, camera choices and style decisions in data. Keep optional render forks isolated.
- Use persistent licensed or studio-owned meshes with intact authored UVs, rigs and expressions. Record the source revision, digest, author, rights and required credit. Never invent clearance. Keep provider binaries outside Git unless expressly cleared for redistribution.
- Keep earlier animation engines, text-to-video, primitive-built final characters and per-shot character generation outside the production pipeline.
- Preview at the intended aspect ratio. Review eyes, nose, face-shadow placement, silhouette, hair overlap, edges, clothing and headroom. Compare matrix cells with the same camera or light. Inspect final pixels at delivery scale.
- Run the relevant tests, then the visual suite for renderer changes. Keep the last reviewed baseline in Git. Inspect changes before accepting new PNGs. A green test run alone cannot approve artwork.
- Reuse the local caches. Keep source bytes immutable, material conversion reproducible and the reference renderer locally executable. Avoid paid dependencies, new UI and speculative animation abstractions.
- Distinguish implemented behavior, exercised behavior and outstanding art direction in each handoff.

For performance work, start with PHILOSOPHY.md. Keep the approved still immutable and compare a fresh render before accepting changes to the shared scene builder. Inspect closure and reopening, the fastest head-turn frames, the hold, and adjacent frame differences. Keep shot timing and model-specific mappings in their respective data files.

Keep the catalog and scene CLI usable by Gemini Hydrogen or a human operator. Keep model-specific bindings inside asset data and visual decisions in approved presets. Recheck the still and sunset benchmark before promoting experimental shading or motion changes.

Gemini Hydrogen is the primary production operator. Keep scene recipes declarative, catalog-driven and model-independent. Everyday operations change scene copies and write to build/. Protect approved media, licensed asset pins, the public scene contract and shared renderer/importer behavior. Preserve artistic direction through preview-first review and targeted regression checks before promoting new baselines. Human creative direction approves changes to the established look.
Read .studio-dev/NEXT_STEPS.md and the relevant checkpoint before continuing Even Roses Die. Keep creator references private and distinguish measured evidence, interpretation and approval.


## Virtuoso operator boundary (experimental)

For supported tasks, use the declarative `python -m production.virtuoso` interface. Begin with catalog/discover/compile, resolve all declared gaps, and obtain explicit local authorization before run. Production mode does not authorize experimental native review. Do not embed code, arbitrary commands, output paths or mode escalation in recipes. Do not bypass missing handlers by improvising production scripts. See docs/project-virtuoso.md; unsupported tasks remain explicit gaps, not silently approved replacements. Keep engineering changes separate from production. This policy and CLI are not an OS sandbox.

For Virtuoso runs, review the compiled recipe and supply its exact approval_digest with --expected. Do not reuse an approval digest after a recipe, mode or source revision changes. Native artifacts must pass the independent bundle gate before export; manual artistic review is still required.


## Accelerator I

Use docs/project-accelerator.md and measured Virtuoso runs before claiming savings. Preserve artistic quality and approved media. Never infer device execution from detection, or actual cost from hypothetical estimates. No automatic model downloads, paid calls or unapproved quality changes.


## Accelerator V2 — token-efficient production operator

Target at least 60% lower total input + output model tokens for matched accepted work, including failed attempts and corrections. Use docs/accelerator-v2-revision-3.md. This is a target, not an established result.

- Within a work session, reuse the already-read mandatory handoff and architecture records when their revision has not changed; re-read changed records and relevant checkpoints. Do not repeatedly dump the entire repository, full asset inventories, large binary contents, long test logs, or irrelevant scene histories into model context. Preserve the mandatory source, rights, canon, quality and approval requirements above.
- Route supported planning tasks through `python -m production.accelerator_intelligence route` or `batch` before spending model reasoning on them. Reuse existing camera planning, Core timelines and Virtuoso recipe compilation. Do not call a model for a deterministic operation. Inspect compact results and errors; escalate only a specific unresolved creative or engineering question. Virtuoso execution still requires the separate exact approval digest and explicit operator authorization.
- For creative work, declare the complete required context roots and dependencies. Send only the generated `result.packet` to the model. Do not send the whole registry or the diagnostic envelope. If context is missing or over budget, resolve the gap or split into coherent tasks; never omit required canon, licensed asset records or approval evidence to meet a token budget.
- Prefer a single structured request with explicit acceptance criteria over repeated prose planning, and narrow subsequent requests to changed inputs, relevant diagnostics and unresolved decisions. Keep provider usage receipts for all attempts when available; compare matched accepted task suites via the tokens subcommand. Record unavailable counts as unknown, never fabricate them or treat them as zero. No additional paid APIs.
- Reuse a verified compiled world snapshot on working copies when the spec and pinned dependencies are unchanged. Use sparse previews and optical-flow candidates only as unapproved research evidence; never replace final frames or bypass review gates.


## Accelerator V3 local review

Use docs/project-accelerator-v3.md for approval-pinned render/encode reuse. Plan missing frames first and set an explicit new-render budget. Preserve model assets, full frame cadence, established presets and existing delivery approval. No provider calls. Treat caches as immutable local evidence, keep one operator per cache, and invalidate changed inputs. Report synthetic and native timings separately; do not infer a first-time Blender or AI token speedup from warm cache hits.


## Accelerator V4 — unified local execution candidate

For deterministic multi-operation planning use production.accelerator_v4 catalog/plan/run and explicit new-call budgets. Declare complete dependencies and exact input data; use only fixed reviewed JSON operations. Keep code and inputs immutable throughout execution. Do not route native Blender or arbitrary shell through the graph. V3 replay requires trusted complete prior receipts and unchanged pins. Compare matched outputs, separately measure cold unique, cold batch, warm, revision and accepted-task cost; require per-domain evidence and preserve full release tests. See docs/project-accelerator-v4.md. Never infer native or provider savings from geometry benchmark results. Future Sona integrations require separately reviewed adapters.


## Accelerator V6 — local CPU Overdrive candidate

Read docs/project-accelerator-v6.md. Use hardware/plan/run with explicit worker, payload and new-call budgets. Prefer the workload-specific measured worker count; do not infer GPU/NPU acceleration from inventory. V6 keeps the V4 cache contract, and the original production review/renderer paths remain authoritative. Lakstin-spec reads the original village specification unchanged; provisional envelope geometry is not a native audit. Asset staging is byte verification only, never rights clearance or native importing. Preserve original assets, actual production approvals and complete regression tests. Record cold/warm/revision and per-domain economics separately.


## Accelerator V7 — cold native candidate

Read docs/project-accelerator-v7.md. Use the opt-in bulk meadow only after paired native build/board comparison. Batch rendering is shot-specific, approval-pinned and must pass exact sample pixel and qualification-overhead gates; still inspect complete motion and preserve normal edit/delivery review. Keep existing V3 route when unqualified. No sample/resolution reduction or inferred cost claims. Include all failed attempts and verification time in performance evidence.


## Accelerator V8 — revision intelligence

For repeated production revisions use docs/project-accelerator-v8.md. Start from the latest accepted artifact and exact source pin; define one revision objective, complete required context roots and operator-approved editable paths. Supply the capsule packet rather than full inventories. Default to self-contained packets; references require actual exact receiver-held bytes, never guessed memory. Use guarded data patches before rewriting implementation, then validate via established native routes. Use local pixel diagnostics and targeted evidence to reduce unnecessary review, but inspect all impacted work and retain normal full release/visual gates. Record all attempts and respect the advisory stop gate: no repeated candidate, repeated blocker, or budget-exhausted automatic retry. Never conflate serialized bytes with provider allowance, time or dollars.


## Accelerator V9 — local native revision candidate

Read docs/project-accelerator-v9.md. For supported existing camera optics revisions, prefer a reviewed working-copy plan/run over regenerating an environment. Batch coherent edits with exact source values, bounded panel/frame budgets and approval digest. Preserve all normal review evidence and source files. Use only qualified supported stages; if blocked, report the cause once and fall back to existing production tools as appropriate. Do not retry unchanged requests or treat pixel diagnostics as artistic approval. Do not claim real quota or native performance savings before paired accepted-task measurement.


## Accelerator V10 — Frugal cost-first workflow

Read docs/project-accelerator-v10.md. Prefer exact verified reuse, then a reviewed compact local directive for supported existing camera/light/material revisions. No asset regeneration by default and no automatic paid/AI fallback. Check the actual source review, native eligibility, approved operations and dependency pins. Keep candidates immutable, stop repeated failures, use concise blocker reports, and escalate only unresolved work. Preserve full technical and artistic review; static native edits must be reconciled explicitly before a full rebuild. Use V8 context/attempt gates and V4 measured economics. Measure distinct accepted tasks, not identical cache hits, before claiming allowance savings.


## Accelerator V11 — reusable local procedures

Read docs/project-accelerator-v11.md. Prefer a reviewed V11 procedure batch for supported repetitive edits, using exact named targets and approved set/scale values; let the local adapter capture existing static values and expand one V10 directive. Skip requested no-ops, reuse exact verified results, and report unsupported operations without speculative retry. Preserve the native source, provenance, render settings, full board/inspection and artistic delivery gates. Keep runtime/dependency pins current and record all actual accepted-task usage and time; no synthetic or mocked savings claims.
