param([string]$Blender='blender',[string]$Bridge="$HOME/Documents/Render-Bridge-V4/render_scene.py",[ValidateSet('inspect','preview','full','shots')][string]$Mode='inspect')
Set-Location $PSScriptRoot
& $Blender -b Blemish.blend --python-exit-code 1 -P $Bridge -- $Mode --output "$PSScriptRoot/bridge-output"
if ($LASTEXITCODE) {throw 'Bridge failed'}
