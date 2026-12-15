# Actors Guilde V1 — performance foundation

Actors Guilde is the studio umbrella for character acting and animation. It owns performance intent, emotional timing, movement and interaction orchestration, rig-aware execution and performance review. Persona and Fursona retain asset and rig generation ownership; Director Forge retains story/camera direction; USS dispatches; Accelerator schedules and caches approved work. Do not replace existing rigging, contact-motion or calibrated score execution.

## Inheritance from Adventorous
The documented Adventorous Studio human-performance, cinematic-director and animal-behavior skills contribute pose vocabulary, gaze intent, emotional states, timed blending, distinct species behavior, background micro-actions and intentional stillness. No old JavaScript, 2.5D geometry or renderer code was copied. Adventorous sources were not available for direct inspection. Its rigid short-form pacing/activity thresholds do not govern dramatic anime acting.

## V1 implemented
- `director.actors_guilde.compile_performance`: versioned independent actor beat compiler; six illustrative emotion presets and four acting profiles, 13 normalized channels, seeded non-synchronized idle/blink patterns, eased expression envelopes, optional intentional stillness, explicit speaker jaw keys and semantic listener gaze.
- Bounds/schema checking, non-overlap per actor, explicit jaw key timing and target validation, deterministic output fingerprint. It never generates speech, infers phonemes, claims lip-sync or moves a rig.
- CLI writes a new JSON review plan exclusively; does not overwrite an existing file. No new paid or runtime dependencies.
- Local focused tests: 9 passed on isolated source files. Git blob hashes checked against local tested files. No Blender runtime, full repository regression, integrated production rig or visual test was available. The data output is explicitly marked planned_not_rendered.

Run from repository root:
```
python -m unittest discover -s tests -p "test_actors_guilde.py" -v
python -m director.actors_guilde examples/actors_guilde/lakstin_rehearsal.json --out build/actors-guilde-review.json
```
Create build/ first if absent. The example uses illustrative jaw keys and no actual audio; it is not canon, a performance approval or a final lip-sync track.

## Integration boundary
Use the existing rigging/performance_rig.py semantic morph names where available. Rig capability discovery must report missing shape keys rather than invent them. Head and breathing values are normalized intentions, not degrees. Gaze targets identify actors but do not yet solve eye or head orientation. Do not directly replace native pose curves. The existing director.score and production.letter_score workflows remain authoritative for calibrated body motion. Build a bounded, additive rig adapter and compare on a copied stage before any production use.

## Next milestones
1. Bind real Persona rigs with per-character anatomical limits; evaluate gaze at world-space eye targets, coordinate eye/head lead, avoid clipping; add additive facial and skeletal actions without erasing authored locomotion.
2. Replace independent fade-to-neutral beats with continuity-preserving coarticulation; layer expressive subtext, anticipation, delayed listener reactions, independent gaze/blink, gesture arcs, weight transfer, hand/prop constraints, foot locking and cloth/hair. Preserve purposeful quiet holds. Do not maximize movement.
3. Use actual recorded alignment for visemes and timing. Validate jaw/viseme and expression combinations against each approved face. Keep approved voices and audio intact.
4. Extend role-specific behavior adapters for Fursona quadrupeds and birds; anatomy-specific locomotion, attention, ears, tail and body balance; no humanoid skeleton assumptions.
5. Build a review gate for gaze accuracy, foot slip, pose continuity, clipping, lip sync and repeatable selective rerenders. Separate technical diagnostics from human artistic approval.
6. Qualify with an original non-canonical Lakstin farewell rehearsal using Kordian, Syren and Astrea. Render matched baseline/candidate views and 2–4 second motion clips, review at 24 fps and delivery aspect, then test another rig and Radawn scene. Record actual time/usage and failures. No release claim until native execution and visual acceptance.

## Known limitations
V1 is a planning foundation, not a full animation engine. Emotional cues fade to neutral at beat boundaries; abrupt semantic gaze target changes are not solved; jaw interpolation is not phoneme animation. No body locomotion, automatic acting choices, actual eye tracking, motion blending across shots, animation layers, cloth or performance review automation is implemented here. Existing studio systems remain unchanged.
