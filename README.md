<div align="center">

# Atelier Studio

**An art-directed, programmable animation and cinematic production ecosystem.**

*Build worlds. Bring characters to life. Make every frame intentional.*

[Architecture](ARCHITECTURE.md) · [Development status](PROGRESS.md) · [Production guide](docs/production.md) · [Research branches](#research-and-development) · [Get started](#getting-started)

</div>

---

## What is Atelier?

Atelier is a local-first cinematic production project built around Blender and Python. It began as a reproducible cel-animation look-development laboratory and is evolving into a collection of specialized technologies for character creation, world building, expressive animation, cinematography, rendering and production review.

The long-term creative direction is stylized 3D animation with the expressive freedom of traditional 2D anime: persistent characters, coherent environments, intentional silhouettes, distinctive lighting and carefully directed movement.

Atelier's goal is not one-click video generation. It is a programmable production environment in which artists can direct, inspect, revise and reproduce individual creative decisions without rebuilding an entire scene.

> **Development status:** Active research and development. The default branch contains the reference production pipeline. More advanced systems are developed and evaluated on independent branches; they are not all merged, mutually compatible or production-qualified.

## Creative vision

| Principle | What it means |
| --- | --- |
| Art before automation | Creative intent, visual quality and performance drive engineering decisions. |
| Persistent identity | Reuse character designs, meshes, rigs, materials and environments across shots. |
| Hybrid animation | Explore expressive 3D movement, stylized deformation and selective 2D-inspired effects. |
| Local-first production | Prefer reproducible local computation and avoid mandatory paid generation services in the reference pipeline. |
| Non-destructive iteration | Preserve approved assets, source animation and reviewed baselines. |
| Evidence before promotion | Distinguish implementation, automated tests, actual renders and artistic approval. |

Read the [Atelier philosophy](PHILOSOPHY.md) for the underlying creative and engineering principles.

## The Atelier ecosystem

The following is a **conceptual system map**, not a claim that every component is connected in a single runtime today.

```mermaid
flowchart TD
    A["Creative direction / scene recipe"] --> B["World and character assets"]
    A --> C["Draftwire / schematic planning"]
    B --> D["Actors Guild / performance"]
    C --> D
    D --> E["Motion and Temporal Sculpting"]
    E --> F["Cinematography, lighting and effects"]
    F --> G["Blender rendering"]
    G --> H["Review and quality assurance"]
    H -->|Targeted revisions| A
    I["USS / coordination"] -.-> B
    I -.-> D
    J["Accelerator / computation and caching"] -.-> E
    J -.-> G
    K["Render Bridge / local workflow"] -.-> G
```

Solid arrows describe the intended production sequence; dashed arrows describe supporting system relationships under development.

### Research and development

The table links to existing development branches as of this README revision. Version numbers identify research checkpoints, not stable product releases. Consult each branch's documentation and evidence before adopting it.

#### Asset and world systems — Sonas

| System | Research focus | Checkpoint |
| --- | --- | --- |
| Persona | Stylized character geometry, identity, wardrobe and rigging | [V12](https://github.com/TreyvoPrime/Atelier/tree/project-persona-v12) |
| Fursona | Creature generation, rigging and stylized animal motion | [V8](https://github.com/TreyvoPrime/Atelier/tree/project-fursona-v8) |
| Buildsona | Modular architectural assets and procedural structure generation | [V8 Genesis](https://github.com/TreyvoPrime/Atelier/tree/buildsona/v8-genesis) |
| Areasona | Settlement layout and spatial organization | [V3](https://github.com/TreyvoPrime/Atelier/tree/areasona/v3) |
| Unified Sona System (USS) | Shared asset contracts and coordination between generation systems | [V8](https://github.com/TreyvoPrime/Atelier/tree/project-uss-v8) |

Vegetation and terrain generation are additional areas of the wider Sona development vision. Their availability depends on the selected research branch and asset pipeline.

#### Performance, cinematography and visual effects

| System | Research focus | Checkpoint |
| --- | --- | --- |
| Actors Guild | Character acting, motion planning and performance control | [V3](https://github.com/TreyvoPrime/Atelier/tree/project-actors-guilde-v3) |
| Motion Sculpting | Pose enhancement, vertex deformation and secondary motion propagation | [V3](https://github.com/TreyvoPrime/Atelier/tree/project-motion-sculpting-v3) |
| Temporal Sculpting | Artist-controlled animation cadence and timing | [V1](https://github.com/TreyvoPrime/Atelier/tree/project-temporal-sculpting-v1) |
| Intensity Forge | Stylized cinematic intensity and effects | [V2 Cataclysm](https://github.com/TreyvoPrime/Atelier/tree/intensity-forge/v2-cataclysm) |
| Texture Forge | Surface and material development | [V1](https://github.com/TreyvoPrime/Atelier/tree/texture-forge/v1) |
| Ascension | Cinematic and animation research | [Integrated branch](https://github.com/TreyvoPrime/Atelier/tree/project-ascension-integrated) |
| Virtuoso | Performance-related production research | [Development branch](https://github.com/TreyvoPrime/Atelier/tree/project-virtuoso) |

The broader Forge roadmap also explores coherent stylized lighting, environment interiors and hybrid 2D/3D compositing. These directions should not be interpreted as completed features of the default branch.

#### Infrastructure and production engineering

| System | Research focus | Checkpoint |
| --- | --- | --- |
| Atelier Core | Shared production runtime and orchestration | [Core 3](https://github.com/TreyvoPrime/Atelier/tree/atelier-core-3) |
| Accelerator | Computation efficiency, caching and revision cost reduction | [Development branch](https://github.com/TreyvoPrime/Atelier/tree/project-accelerator-v2) |
| Atelier Wires / Draftwire | Structured schematics, spatial planning and validation | [Wires V2](https://github.com/TreyvoPrime/Atelier/tree/atelier-wires-v2) |
| Synapse | Production-system coordination and review research | [Development branch](https://github.com/TreyvoPrime/Atelier/tree/project-synapse) |
| Render Bridge | Local rendering and review workflow | [V4](https://github.com/TreyvoPrime/Atelier/tree/render-bridge-v4) |
| Production qualification | Cross-system testing and evidence gathering | [V1](https://github.com/TreyvoPrime/Atelier/tree/atelier-production-qualification-v1) |
| Unity | Coordinated integration and regression evaluation | [V1](https://github.com/TreyvoPrime/Atelier/tree/atelier-unity-v1) |

Explore the [full branch catalog](https://github.com/TreyvoPrime/Atelier/branches) for additional experiments.

## Research spotlight: expressive anime movement

Motion Sculpting is a specialized Actors Guild initiative. Its development progresses from understanding skeletal motion to expressive geometry and interconnected secondary dynamics.

| Checkpoint | Implemented research focus |
| --- | --- |
| [V1](https://github.com/TreyvoPrime/Atelier/blob/project-motion-sculpting-v1/docs/motion-sculpting-v1.md) | Reversible quaternion pose enhancement, motion analysis and contact-preserving safeguards. |
| [V2](https://github.com/TreyvoPrime/Atelier/tree/project-motion-sculpting-v2) | Adaptive vertex deformation, material-dependent flexibility and temporal recovery. |
| [V3](https://github.com/TreyvoPrime/Atelier/blob/project-motion-sculpting-v3/docs/motion-sculpting-v3.md) | Coupled motion propagation, damped dynamics and secondary garment and hair response. |

The V3 checkpoint documents 45 passing focused numerical tests and evaluation on three existing character assets. This is research evidence, not a claim of full Blender playback, general collision safety or production-ready animation quality.

Future directions include procedural smear geometry, camera-aware deformation and artistically controlled hybrid effects.

## Production applications

Atelier research is motivated by original animated productions, including:

- **Even Roses Die** — a stylized medieval-fantasy anime project, emphasizing expressive character acting, coherent locations and cinematic supernatural effects.
- **Rue’s Reserve** — an animated animal series, providing a different production context for creature animation, environment staging and episode workflows.

Production assets, footage and approved scene files may be maintained separately from this public code repository. Their existence does not imply that every production technology is released here or cleared for redistribution.

## Reference visual benchmark

<div align="center">

<img src="benchmarks/hero-final.png" alt="Atelier reference cel-shaded sunset portrait" width="800">

*Original cel-shading laboratory benchmark, not an Even Roses Die production render.*

</div>

| Demonstration | Evidence |
| --- | --- |
| Lighting and camera studies | [Visual contact sheet](benchmarks/contact-sheet.png) |
| Facial performance and timing | [Sunset performance video](benchmarks/sunset-performance.mp4) · [Timecoded frame review](benchmarks/performance-sheet.jpg) |
| Full-body scene staging | [Arrival benchmark](benchmarks/arrival-performance.mp4) |

**Benchmark attribution:** HairSample_Female, pixiv / VRoid Studio, CC0. Atelier provides shader conversion, lighting, pose controls, framing and background composition. See [publisher terms](https://vroid.pixiv.help/hc/en-us/articles/4402614652569) and the [asset registry](docs/registry.md).

## Getting started

### Reference pipeline requirements

- 64-bit CPython 3.11.
- Blender 4.5.3 through the pinned Python module; a separate Blender executable is not required for the reference lab workflow.
- A compatible EEVEE GPU and driver.
- FFmpeg with libx264 on PATH for video assembly.

The documented reference environment was verified on Windows. Independent research branches may have additional requirements.

### Setup on Windows

```powershell
git clone https://github.com/TreyvoPrime/Atelier.git
cd Atelier

py -3.11 -m venv .venv
.venv/Scripts/python -m pip install -r docs/windows-lock.txt
.venv/Scripts/python -m pip check
.venv/Scripts/python -m unittest discover -s tests -v
```

### Render the original look-development study

```powershell
.venv/Scripts/python -m production.lab hero
```

### Run a catalog-driven scene

```powershell
New-Item -ItemType Directory -Force build | Out-Null
Copy-Item benchmarks/scene-arrival.json build/my-scene.json

.venv/Scripts/python -m production.scene build/my-scene.json --validate
.venv/Scripts/python -m production.scene build/my-scene.json --output build/my-preview --quality preview
```

Review the preview before running a final render to a fresh output directory. The reference workflow downloads a pinned, licensed benchmark asset on first use and reuses the local cache thereafter.

For alternate configurations, asset registration, offline caching and troubleshooting, follow the [runbook](docs/runbook.md) and [handoff guide](HANDOFF.md).

## Repository organization

| Path | Responsibility in the reference pipeline |
| --- | --- |
| `engine/` | Scene lifetime, validation and rendering |
| `assets/` | Asset manifests, identity and provenance |
| `geometry/` | Import and geometry adapters |
| `animation/`, `expressions/` | Motion conventions and expression data |
| `materials/`, `styles/` | Cel shading and artistic presets |
| `cinematography/`, `lighting/` | Camera and light configuration |
| `production/` | Scene recipes, staging, caching and assembly |
| `benchmarks/` | Reference scenes and visual evidence |
| `tests/`, `docs/` | Validation, documentation and reproduction steps |

Research branches extend this structure with their own systems. See [Architecture](ARCHITECTURE.md) for the reference implementation and each branch for its specific contracts.

## Development philosophy and qualification

Atelier develops difficult technologies independently when deeper research is needed, then brings selected revisions together for integration and production testing.

```mermaid
flowchart LR
    A["Research"] --> B["Isolated prototype"]
    B --> C["Automated tests"]
    C --> D["Actual asset benchmarks"]
    D --> E["Visual review"]
    E --> F["Integration qualification"]
    F --> G["Creator approval"]
    E -->|Revise| B
    F -->|Regression| B
```

A passing test suite is necessary but does not approve artwork. Production qualification should verify exact asset and code revisions, spatial consistency, reproducibility, native playback, visual quality and measured cost. Preserve the last approved baseline and record unresolved issues.

### Current priorities

1. Qualify expressive character motion on actual rigs and native Blender playback.
2. Improve hair, clothing, contact and collision handling.
3. Develop hybrid 2D/3D movement, compositing and visual language.
4. Connect compatible world, asset and performance systems without introducing regressions.
5. Reduce revision and rendering costs through measured local computation and caching.
6. Validate complete cinematic sequences before promoting research checkpoints.

## Documentation

- [Architecture](ARCHITECTURE.md) — reference technical structure.
- [Progress](PROGRESS.md) — delivered capabilities and limitations.
- [Handoff](HANDOFF.md) — production operation and edit boundaries.
- [Runbook](docs/runbook.md) — reproducible setup and asset staging.
- [Production scene specification](docs/production.md) — catalog-driven scene workflows.
- [Dependency and asset registry](docs/registry.md) — provenance and licensing.
- [Working on Atelier](AGENTS.md) — development and review rules.
- [Philosophy](PHILOSOPHY.md) — creative principles.

## Asset rights and contributions

Respect the source terms and redistribution permissions of all assets and dependencies. The public visibility of this repository does not itself grant permission to reuse separately owned character designs, production footage or third-party assets. Refer to applicable license notices and the asset registry.

For development work, start with the relevant branch documentation, preserve approved baselines, and report exactly what was implemented, tested and visually reviewed. Keep credentials and private production references out of Git.

---

<div align="center">

**Atelier Studio**

*Artistry through engineering. Engineering in service of artistry.*

</div>
