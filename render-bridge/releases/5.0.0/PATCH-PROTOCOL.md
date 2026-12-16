# Render Bridge V2 — data-only channel protocol

The public branch `render-bridge-v2` contains `render-bridge/channel.json`.
The channel is `{ "schema": 1, "status": "idle", "releases": [] }` initially.
Only put approved, non-sensitive data here. For private revisions use local JSON.
A release is a complete patch object embedded in the `releases` array. The
same object can be imported directly through the desktop application.

Example (illustrative dummy scene, NOT a patch for Departure):

```json
{
  "schema": 1,
  "release": "Demo-R2",
  "base_sha256": "REPLACE_WITH_EXACT_CURRENT_SCENE_SHA256",
  "operations": [
    {"kind":"object_keys", "object":"Cube", "property":"location",
     "clear":[1,20], "keys":[[1,[0,0,0]],[20,[0,0,1]]], "interpolation":"LINEAR"},
    {"kind":"bone_keys", "object":"Rig", "bone":"upper_arm_L",
     "property":"rotation_quaternion", "keys":[[1,[1,0,0,0]]]},
    {"kind":"shape_keys", "object":"Face", "shape":"Smile", "keys":[[12,0.25]]},
    {"kind":"camera_lens_keys", "object":"Camera", "keys":[[1,45]]},
    {"kind":"camera_marker", "object":"Camera", "frame":1},
    {"kind":"motion_blur", "enabled":true}
  ]
}
```

Transforms use Blender local coordinates, Euler rotations in radians, and
quaternions in WXYZ order. Target rotation mode must already match. Optional
`clear` removes keys in the given range on the selected property only.
Interpolation defaults to BEZIER; LINEAR and CONSTANT are accepted. Marker
operations replace camera assignments at the exact frame only. All frame
numbers must lie within the source timeline. Existing data block names must
be exact. Do not guess target names. The application will reject a wrong base
SHA, invalid property, unsupported operation, invalid values or excessive patch.
A saved update creates a separate output scene, never the input scene.

When developing a new revision, test it in Blender, review the operations and
render representative samples. For a local revision, its new file hash is
available using Copy scene SHA-256. The current RC3 master uploaded to this
conversation had SHA-256:
`06a36fab3ec99d729d0e42c0ad5cfd86ea06a05cf8c8582243ae5fb871235edb`.
If a local copy was resaved, use its actual SHA and verify that its semantic
content matches the intended baseline rather than blindly changing the hash.

This protocol intentionally does not execute Python downloaded from GitHub.
A user reviews and confirms the patch. A local hash pins the approved patch
contents against accidental edits; it is not a digital signature or a guarantee
of artistic correctness. Do not share GitHub credentials or production assets.
