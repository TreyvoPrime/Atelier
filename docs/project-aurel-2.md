# AUREL 2 — cinematic anime look review

All nine roadmap areas now have initial opt-in implementations or authoring tools. None of the Blender-dependent paths is qualified in production yet. Existing renderer, approved media and source stage are preserved. No paid API.

## Use

Run with the existing Blender 4.5 Python environment from the checkout root. Use a fresh output directory and the exact SHA-256 of a packed, reviewed source stage. Start with the look recipe from docs/project-aurel.md, including role bindings and optional authored face maps. Wrap it with a cinema object. All binding names below are illustrative, not actual production assets.

    {
      "look": {
        "version":"atelier.anime-look/1",
        "stage_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "bindings":[
          {"object":"Hero","slot":0,"material":"Face","role":"face","face":{"left":"FaceL","right":"FaceR","uv":"UVMap","yaw":0}},
          {"object":"Hair","slot":0,"material":"Hair","role":"hair"},
          {"object":"Wall","slot":0,"material":"Stone","role":"stone"}
        ]
      },
      "cinema": {
        "head_lights":[{"object":"Hero","slot":0,"rig":"Rig","bone":"Head","key":"Key","forward":[0,1,0],"right":[1,0,0]}],
        "hair":[{"object":"Hair","slot":0,"uv":"UVMap","mask":"HairHighlight","strength":0.2}],
        "pigment":[{"object":"Wall","slot":0,"scale":0.7,"strength":0.09}],
        "lighting":{"mood":"interior","key":"Key","fill":"Fill","rim":"Rim"},
        "depth":{"start":10,"depth":60,"strength":0.18,"color":[0.45,0.55,0.7]},
        "atmosphere":{"center":[0,0,5],"size":[20,20,10],"density":0.003,"anisotropy":0.35,"color":[0.8,0.85,1]}
      }
    }

    python -m production.aurel compare STAGE.blend RECIPE.json build/aurel2-review 149 150 151

Omit any unneeded optional cinema section. Test modules independently before combining. The optional expression section is a list of mesh bindings with object, start, end, cues (shape,start,peak,end,weight), optional groups (lists of mutually bounded shape names), correctives (a,b,shape,gain), step (1–3), protected (frames). It requires existing relative morph targets and unanimated, unshared shape-key data; it refuses existing action/NLA/driver conflicts. Never substitute it for calibrated lip sync. Face tracking uses evaluated head-bone and light transforms per rendered frame and authored local forward/right axes. Face maps should agree at back orientation. Hair highlight mask is an authored Non-Color image on a suitable UV; not full anisotropic strand simulation. Painterly pigment is subtle world-space tonal breakup on explicitly bound surfaces, not generated brush-painted textures or geometry. Lighting is deterministic mood-based gain adjustment of existing, explicitly named lights; no automatic artistic light placement. Depth uses a single-layer mist pass inserted into the existing compositor, opaque scenes only. Scattering uses a bounded native volume; benchmark its cost. No scene saved.

    python -m production.aurel exposures 1 96 --step 2 --protect 17 --protect 18
    python -m production.aurel repair previous.png current.png following.png stationary-mask.png candidate.png --stationary-same-shot

Exposure schedule is an authoring plan, not automatic body/camera retiming. Expression cues can be stepped without changing the render timeline; preserve blinks, speech, contact and camera motion separately. Temporal repair is a conservative three-frame neutral-luma outlier filter on an operator-certified stationary mask; not general motion-aware anti-aliasing. Never use across cuts, intentionally flashing light, moving hair or faces. No automatic final-frame promotion.

## Qualification

Five pure Python/NumPy tests passed: head axes, grouped corrective expressions, protected exposure frames, stationary mask outlier repair, rejection when adjacent frames differ. The native Blender adapters and integrated A/B path were not executed in this environment. Validate them on a clean working copy with actual rig, masks, stage and compatible Blender. Inspect matched full-resolution stills and contiguous motion samples; verify material identity, eyes, outlines, contact, lighting, atmosphere, grading, flicker and audio sync. Reject any regression. Record timings per module and all AI usage; retain Accelerator's 60% token-reduction target. No measured 5x quality gain, actual anime-level result or render-cost claim.

Blender references: https://docs.blender.org/manual/en/4.5/render/cycles/world_settings.html and https://docs.blender.org/api/4.5/bpy.types.ViewLayer.html . Mist pass and Eevee volume/shader behavior require native testing.
