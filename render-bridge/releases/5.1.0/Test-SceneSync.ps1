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

 $source=[pscustomobject]@{project='Project';scene='Phoenix';revision='RC3';source='drive';kind='source';builder='atelier-python-v1';bundle=[pscustomobject]@{bytes=5;sha256=('a'*64)}}
 $sd=[pscustomobject]@{schema=2;status='ready';release=$source}
 Assert ((V5-Validate $sd).kind -eq 'source') 'schema 2 source'
 $sd.schema=1;Reject {V5-Validate $sd} 'schema 1 source rejected';$sd.schema=2
 $source.builder='cmd';Reject {V5-Validate $sd} 'arbitrary builder rejected';$source.builder='atelier-python-v1'
 $source.bundle.bytes=0;Reject {V5-Validate $sd} 'zero-size source rejected';$source.bundle.bytes=5
 $source.source='github';Reject {V5-Validate $sd} 'unpinned GitHub source rejected';$source.source='drive'
 Add-Type -AssemblyName System.IO.Compression.FileSystem
 foreach($bad in @('../outside.py','C:/bad.py','assets/CON.txt','run.bat','a/../b.py')){
  $archive=Join-Path $root ([Guid]::NewGuid().ToString('N')+'.zip')
  $z=[IO.Compression.ZipFile]::Open($archive,[IO.Compression.ZipArchiveMode]::Create)
  try{$e=$z.CreateEntry($bad);$w=New-Object IO.StreamWriter($e.Open());$w.Write('x');$w.Dispose()}finally{$z.Dispose()}
  $unpack=Join-Path $root ([Guid]::NewGuid().ToString('N'));New-Item -ItemType Directory -Path $unpack|Out-Null
  Reject {V51-Extract $archive $unpack} "reject source archive $bad"
 }

 Write-Host "$n tests passed."
}finally{if(Test-Path $root){Remove-Item -LiteralPath $root -Recurse -Force}}
