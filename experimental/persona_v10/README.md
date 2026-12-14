# Persona V10 RC1 — production candidate (review only)

This is an incremental release of the native V9 character generator, not a finished cinematic engine. The entire V9 Python foundation is included in the downloadable package. There are zero Meshy calls.

## V10 additions
- Targeted garment repair opens artificially capped coat hems. Targeted outward hair-tip displacement is accepted only after a sampled improvement. All edits preserve existing face and iris geometry. Open garment meshes are intentional.
- Timed expression and viseme cues from external alignment are validated and blended into a thirteenth GLB animation clip. This does not analyze audio or generate phoneme timestamps. The original V9 13 morph controls, 10 emotion presets, 7 visemes, 40 joints, wardrobe options and reduced-order cloth motion remain.
- A content-addressed, review-only asset vault pins source, character specification, wardrobe, cue inputs and runtime versions. Cached reads verify exact file hashes. No asset is automatically approved for production.
- A machine-readable release gate distinguishes sampled geometry results from native Blender import, walking, complete cloth physics, artistic review and Atelier integration. CPU diagnostic images do not certify native cel shading.

## Reproduce from the source directory

Use the dependencies in requirements.txt (tested with Python 3.13, NumPy 2.3.5, trimesh 4.11.1, SciPy 1.17.0, Pillow 12.3.0).

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m persona.release_v10 --spec designs_v7/rosery.json --vault build/vault
python -m persona.release_v10 --spec designs_v7/kordian.json --wardrobe wardrobes/travel_coat.json --vault build/vault
python -m persona.release_v10 --spec designs_v7/rosery.json --wardrobe wardrobes/layered_dress.json --cues examples/performance.json --duration 1.8 --vault build/vault
```

Each asset directory contains `character.glb`, `review.jpg`, `report.json`, and a hash manifest. Repeat a command to verify a cache hit. The Blender smoke script in `tools/qualify_blender.py` is an unexecuted local qualification adapter: pass a generated GLB and a new `.blend` path, then inspect action/NLA playback and actual shader conversion. Do not overwrite approved production scenes.

## Production gates still open
The engine remains multipart. The model rigs are not walking-qualified; garment motion is a bounded spring approximation, not a full drape or self-collision solver. The new cue system needs an external audio alignment source. No 30–40-control facial or 25-garment milestone is claimed. Reference-driven geometry is still manual, actual Atelier/DraftWire/Accelerator integration, Blender validation, artist approval, and the controlled recreation of The Letter remain required. Rosery's 27,080 triangles exceed the revised 25,000 target. Kordian's reference design is provisional. Sampled checks are not exhaustive.
