# Blemish · Orchid 02

Review candidate for Even Roses Die. Open Blemish.blend in Blender 4.5 or Studio/project.godot in Godot 4.8. The scene plays a silent 16 second loop. See Review/index.html for the full review. The proposed Orchid Mantis spirit remains a design direction.

## Changes and art review

The original Blemish 01 source SHA256 was BF05775492AF29612D5E1E89B50F8F4127D5345E7BAE89560192BA88BAE1398E. This is a project-specific procedural adaptation for Even Roses Die. The original remains separate. The source references are private and excluded. The [mantis photograph](https://charliuss.files.wordpress.com/2013/10/orchid-mantis.jpg?w=630) informed the overlapping shoulder lobes, rose edging and tapered silver clasp. No photographic texture was used.

The new silhouette keeps the pink crest, high collar and long tails. Layered shoulder shells, boot and wrist details, raised seams, a lined curved hem, broader hair clumps and rose brows distinguish this pass. The belt motif replaces the rose. The silhouette and palette are readable under the four lighting setups. Color proportions are approximate. The sleeve and shoulder transition still looks stiff, the long panels look angular in profile and a few hair tips cross the shoulders on turns. The facial set is subtle and the concern mouth is uneven. Give the shoulders, mouth and hair another review before approving close dialogue shots. No numerical quality scores are assigned.

## Technical review

Blender source has 38 deform bones and 268 meshes. The rig has keyed spine, neck, head, legs, ankles, toes, arms, digits, hair and coat chains. Edit the action in Pose Mode. Face keys live on individual facial meshes. Six expression poses are centered at seconds 8.5 through 13.5 in order of composure, amusement, focus, concern, surprise and resolve. Blink and Speak add two controls. The speech key is a placeholder for further articulation. The hands use one bone per digit. No animator IK interface or phoneme library is included.

Frames 1–120 test an in-place walk, 121–240 the turn and delayed fabric and hair, 241–420 the expression sequence and 421–480 the conversational gesture. The Godot camera tracks the walk using a moving set. Secondary motion is keyed, without collisions. Check floor contact and hem clearance again with root travel. Body and material checks are visual samples, not exhaustive collision tests. The Blender and Godot lighting differ. The Godot shader uses stylized diffuse response, view-dependent edge darkening and a directional highlight. No dedicated face shadow map or baked AO. Tangent generation is disabled because the procedural shader needs no UV tangents.

See validation.json for 17 sampled frame bounds, zero unweighted vertices and 148316 triangles, down from 397456 in the first rigged export. This is still a hero mesh. No runtime LOD or performance budget approval. Godot clean import and 480-frame H.264 decode passed. The neutral and courtyard pairs use the same camera and lights within each image. Comparison guests use their own existing materials and are scaled for viewing. Mystery and Rosery are legacy stand-ins.

## Reproduction

Run Bridge.ps1 -Mode inspect -Blender with the path to Blender and Render Bridge V4 installed. Inspect passed for frames 1–480 at 30 fps. A three-frame preview test also encoded. The full video was captured in Godot. The .blend has its own camera and lights. bridge.json is a separate checksummed Atelier packet.

For a rebuild use a copy of this directory inside the Atelier checkout. Run python prepare.py with numpy, scipy, trimesh and Pillow installed, then blender -b --python-exit-code 1 -P build.py, python combine.py and blender -b Blemish.blend -P validate.py. The generated motion.json is included. The build uses Atelier contact_motion.ease, Persona facial timing and the USS contract validator. Wardrobe 5 fabric parameters are recorded for reference. Geometry, cloth movement, expression shapes and shading are custom. No direct invocation of branded Morphogenesis, Actors Guild, Motion Sculpting or Graphics & Lighting Forge was verified.

Run Godot with --headless --path Studio --import and then --path Studio -- --inspect. Add --motion instead of --inspect to capture 480 JPEGs in Review. Encode with FFmpeg at 30 fps. Optional comparison models flamora.glb, mystery.glb and rosery.glb under Studio are deliberately excluded from distribution. Guest stills are supplied. No creator photos or provider source meshes are included.
