param([ValidateSet('inspect','preview','full','shots')] [string]$Mode='inspect',[string]$Blender='blender',[string]$Bridge="$HOME/Documents/Render-Bridge-V4/render_scene.py")
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
& $Blender -b ThreeHearts.blend -P $Bridge -- $Mode --output "$PSScriptRoot/bridge" --audio "$PSScriptRoot/Mix.wav" --subtitles "$PSScriptRoot/ThreeHearts.srt"
if ($LASTEXITCODE) {throw 'Bridge failed'}

