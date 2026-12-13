# Performance score v1 • audit and operator guide

## Reproduce

Run from the checkout root with the Atelier Python environment. No external service is needed. Use the existing private Letter build and keep the original files in place.

- `python -m production.letter_score` validates productions/roses/letter/score.json with bindings.json and writes a canonical plan. Pass --recipe with another JSON file for a variation. The key includes the calibrated profile, timeline, source revisions and sorted action cues.
- Add `--execute` to open the pinned stage, bake the action layers and write a separate review scene and execution record in build/letter-02 under the score key. This is a trusted local production adapter. A different set needs its own calibrated mappings. The initial shot cameras, sound timing, background and existing deformation rig come from the cached stage.
- `python -m production.score_review 149 211 261 347 450` renders only the named frames. The comparison has baseline on the left and the new 30% preview on the right. Resolution and sampling differ. It is for staging and acting review only.
- `python -m production.score_motion` samples frames 279–312 between voice takes. The silent interval deliberately excludes spoken lines.
- `python -m production.ward_studies build capital`, then replace build with render and finally preview. The capital scene has its own output folder. The reference stays private. The palette, placement anchors and camera interpretation are in productions/roses/living-capital.json. The previous Radawn draft and benchmark footage remain available.

The director.score registry accepts walk, sit, speak, reach, grasp, place, look, listen and express. Each cue identifies an actor, named target, and inclusive start/end frames. Only facial and head layers accept fractional strength. The adapter requires one approach and sit for the incoming actor and one reach for each participant. Grasp denotes an already held prop from the first frame. Place must follow it directly. Speaking requires exactly the calibrated takes. Unsupported actions, missing targets and mismatched takes fail explicitly.

## Production audit

| Capability | What executed or remains manual | Evidence and limits |
|---|---|---|
| Set and character preparation | The original kit assembly, UV/texture checks, Kordian joint fit and Rosery imported skeleton are retained. Body dimensions, eye landmarks, material choices, seat and prop coordinates require calibration. | Baseline spatial and material checks exist. No general auto-fit or rights approval. |
| Performance | The former Letter pose loop and hand pivot now use studio.table_performance and studio.performance_layers. The compiler schedules the two-seat solver, nods, pre-calibrated head turns, asymmetric brow deformations and speech keys. | Tested on the two source rigs. The silent reaction and five samples show modest acting changes. The head turns use authored offsets. No general eye-target solver or verified phoneme alignment. |
| Interaction | Two-bone IK, timed arm extension, seated leg motion and rigid attachment rotate about a supplied grip. | Bone-to-bounds distance is a proxy. Finger contact, collision-free seating, pickup, transfer, standing, cloth and hair remain open. The chair retains its earlier baked slide. |
| Lighting and direction | The profile sets named light powers, while existing camera cuts, movement, soft focus, bounce, material treatment and key lighting remain staged. | EEVEE preview only. No renderer comparison or automated relighting. No additional cinematography approval. |
| World | The reference led to a lower market viewpoint, stepped district anchors, red awnings, stone arches and elevated citadel. The first pass blocked the street. Moving the lower wards west and clearing rocks reopened the view. | Three stills and 96 motion frames visually sampled. Regular roof silhouettes, repetitive façades, sparse crowd, simplified sky, terrain and missing interiors remain. This does not replace all prior Radawn sets. |
| Quality and iteration | Existing inspection and per-frame change tests, source hashes, revision routing and operator comparison helpers. Shot revision counts are supplied by the operator. | Technical checks cannot judge dramatic performance. Human image review required. No autonomous correction or independent visual model was run. |
| Cross-model evidence | The contract tests reorder equivalent cues and reject mismatched comparison inputs. director.comparison.compare consumes operator run records. | Fixtures only. No matched Astra/Hydrogen trials, no measured gap reduction and no creator approval. |

## Checkpoint

33 focused tests passed across score, execution, performance review, inventory, cinema and rig modules. The original film has a read-only, content-addressed backup under build/baselines. Five sample frames and the silent reaction ran against the same stage hash. The maximum measured distance from hand control to paper bounds was 0.032 mm. Benchmark 02 remains a partial rehearsal. Next, verify actual finger and chair mesh contacts and align speech from recorded phoneme boundaries before committing to a new complete movie.
