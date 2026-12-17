# Run in Windows PowerShell 5.1: powershell -NoProfile -File Test-SceneSync.ps1
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'SceneSync.ps1')
$n=0
function Assert($ok,$name){if(!$ok){throw "FAIL: $name"};$script:n++;Write-Host "PASS: $name"}
function Reject($action,$name){$failed=$false;try{& $action | Out-Null}catch{$failed=$true};Assert $failed $name}
$root=Join-Path ([IO.Path]::GetTempPath()) ('rb5-test-'+[Guid]::NewGuid().ToString('N'))
try{
 $drive=Join-Path $root 'Atelier';$cache=Join-Path $root 'cache'
 $src=Join-Path $drive 'RenderBridge-Inbox\Project\Phoenix\RC3'
 New-Item -ItemType Directory -Path $src -Force | Out-Null
 $f=Join-Path $src 'scene.blend';[IO.File]::WriteAllText($f,'test payload (not Blender)')
 $a=[pscustomobject]@{bytes=(Get-Item $f).Length;sha256=(Get-FileHash $f).Hash.ToLowerInvariant()}
 $r=[pscustomobject]@{project='Project';scene='Phoenix';revision='RC3';source='drive';packed=$true;blend=$a}
 $d=[pscustomobject]@{schema=1;status='ready';release=$r}
 Assert ($null -eq (V5-Validate ([pscustomobject]@{schema=1;status='idle'}))) 'idle'
 Assert ((V5-Validate $d).revision -eq 'RC3') 'valid manifest'
 foreach($bad in @('..','a/b','a\b','CON','a:stream','a ')){Reject {V5-Name $bad} "reject path $bad"}
 $r.packed=$false;Reject {V5-Validate $d} 'unpacked';$r.packed=$true
 $r.source='github';Reject {V5-Validate $d} 'missing immutable commit';$r.source='drive'
 $a.bytes=0;Reject {V5-Validate $d} 'invalid byte count';$a.bytes=(Get-Item $f).Length
 $one=V5-Prepare $r $drive $cache;Assert (!$one.cached) 'first stage'
 Assert (V5-Matches (Join-Path $one.root 'RC3.blend') $a) 'staged integrity'
 $two=V5-Prepare $r $drive $cache;Assert ($two.cached -and $two.root -eq $one.root) 'reuse validated cache'
 [IO.File]::WriteAllText((Join-Path $one.root 'RC3.blend'),'corrupt')
 $three=V5-Prepare $r $drive $cache;Assert (!$three.cached -and $three.root -ne $one.root) 'corrupt cache recovery'
 Remove-Item -LiteralPath $f
 $r.revision='RC4';Reject {V5-Prepare $r $drive $cache} 'missing Drive payload'
 Assert (@(Get-ChildItem $cache -Recurse -Force -Directory|Where-Object Name -like '.stage-*').Count -eq 0) 'no abandoned staging'
 Write-Host "$n tests passed."
}finally{if(Test-Path $root){Remove-Item -LiteralPath $root -Recurse -Force}}
