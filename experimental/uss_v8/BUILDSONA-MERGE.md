# Buildsona × USS — research convergence agreement

This is a proposed merge plan; the independent Buildsona research has not been inspected or merged. The current compatibility baseline is Buildsona V7 RC2 at `73e179e63a1f9e03fd286ca7aa27385b0ee9345f`. Preserve both workstreams.

## Ownership

| Owner | Responsibility |
| --- | --- |
| Buildsona | Architectural algorithms, geometry, modular kit, doors/windows, LODs, architectural materials, local quality checks, native manifests |
| USS | Capability registration, source and asset receipts, dependency coordination, scope, cross-Sona constraints and review, revision proposals |
| Areasona | Building site selection, foundation and terrain adaptation, road networks, composition, density and environmental assembly |
| Core | Canonical state, approved artifact execution and authority |

A terrain incompatibility may be detected in USS, but Buildsona owns architectural changes and Areasona owns placement or foundation adaptation. Do not copy two versions of the same geometry generator into USS.

## Integration sequence

1. Keep both source branches and all existing assets unchanged; identify the actual source revisions, common ancestry and worktree status. Create a separate integration branch locally once both sources are accessible. Do not merge main or push without authorization.
2. Inventory new Buildsona algorithms and compare native recipe IDs, manifest schema, geometry format, units, LODs, door pivots and material exports. Preserve superior research in Buildsona. Use a version-specific adapter, never force a different schema into the old RC2 reader.
3. Export a versioned `uss.handoff/1` contract with stable semantic entity IDs and new native revisions, all file hashes, source commit and original native metadata. Keep old artifacts immutable. Record source build provenance independently.
4. Run `uss.convergence.compare_handoffs(old, new)` on the two manifest sets. For changed entities inspect geometry/texture/rig/door differences and downstream dependencies. Treat removals as blocked dependencies, not silent replacements. V6 plan invalidation and receipt checks must be used when accepting new inputs.
5. Supply the chosen GLB hashes to actual Areasona composition; use its own layout mechanism and preserved hierarchy. For the pinned V3 prototype, its fixed required filenames and all 40 inputs must be satisfied; it may not accept a new asset without an adapter update. Use V7 intake to compare transforms and geometry against exported layout, then run upstream validation and native scene checks.
6. Run old/new Buildsona regression, real geometry/door/material compatibility tests, native scene composition and render review. Test one targeted building change and show unaffected asset receipts unchanged. Accept or roll back by selecting exact revisions; no automatic overwrite or canon update.

## Merge acceptance

No loss of working Buildsona generators, no competing USS architectural engine, no competing Areasona layout engine, valid source and file provenance, preserved identity and transforms, measured native compatibility, explicit human review, and clean rollback path. Report actual changed files, commit IDs, tests, runtime and remaining limitations. Do not claim completion until real source and outputs are available.
