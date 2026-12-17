# Render Bridge 5.1: verified packed scenes or explicitly launched trusted source builds. Polling never runs code.
$script:v5Channel='https://api.github.com/repos/TreyvoPrime/Atelier/contents/render-bridge/scene-channel.json?ref=render-bridge-v5'
$script:v5Poll=$null
$script:v5Stage=$null
$script:v5Next=[DateTime]::MinValue
$script:v5Launch=$false
$script:v513LastPhase=-1
$script:v514CancelPath=$null
function V514-Cancelled { return ($script:v514CancelPath -and (Test-Path -LiteralPath $script:v514CancelPath)) }
function V514-CheckCancel { if(V514-Cancelled){throw 'Scene preparation cancelled; no render started.'} }
function V5-Name($v) {
 if($v -isnot [string] -or $v -notmatch '^[A-Za-z0-9][A-Za-z0-9 _-]{0,63}$' -or $v.EndsWith(' ') -or $v -match '^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])$'){throw 'Invalid scene channel name.'}
 return $v
}
function V5-Artifact($a,$limit) {
 if(!$a -or $a.sha256 -isnot [string] -or $a.sha256 -cnotmatch '^[0-9a-f]{64}$' -or ($a.bytes -isnot [int] -and $a.bytes -isnot [long]) -or $a.bytes -lt 1 -or $a.bytes -gt $limit){throw 'Invalid artifact hash or byte count.'}
}
function V5-Validate($d) {
 if(!$d -or $d.schema -notin @(1,2) -or $d.status -notin @('idle','ready')){throw 'Invalid scene channel schema.'}
 if($d.status -eq 'idle'){return}
 $r=$d.release
 if(!$r){throw 'Missing scene release.'}
 $null=V5-Name $r.project;$null=V5-Name $r.scene;$null=V5-Name $r.revision
 if($r.source -notin @('drive','github')){throw 'Unsupported delivery source.'}
 if($r.source -eq 'github' -and ($r.commit -isnot [string] -or $r.commit -cnotmatch '^[0-9a-f]{40}$')){throw 'GitHub payload must pin a commit.'}
 if($d.schema -eq 2){
  if($r.kind -cne 'source' -or $r.builder -cne 'atelier-python-v1' -or $r.blend -or $r.packed -eq $true){throw 'Invalid source build declaration.'}
  V5-Artifact $r.bundle 104857600
  if($r.audio){V5-Artifact $r.audio 1073741824}
  if($r.subtitles){V5-Artifact $r.subtitles 10485760}
  return $r
 }
 if($r.kind -and $r.kind -ne 'packed'){throw 'Source builds require schema 2.'}
 if($r.packed -ne $true -or $r.packed -isnot [bool]){throw 'Only self-contained packed scenes are supported.'}
 V5-Artifact $r.blend 2147483648
 if($r.audio){V5-Artifact $r.audio 1073741824}
 if($r.subtitles){V5-Artifact $r.subtitles 10485760}
 return $r
}
function V5-ReadChannel {
 $ErrorActionPreference='Stop'
 [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
 # Query the authoritative branch contents API, not the raw CDN's cached branch alias.
 $headers=@{'Accept'='application/vnd.github.raw+json';'Cache-Control'='no-cache, no-store, max-age=0';'Pragma'='no-cache';'X-GitHub-Api-Version'='2022-11-28'}
 try{
  $w=Invoke-WebRequest -UseBasicParsing -Uri $script:v5Channel -Headers $headers -UserAgent 'Atelier-RenderBridge/5.1.1' -MaximumRedirection 0 -TimeoutSec 20
 }catch{throw ('GitHub scene channel request failed: '+$_.Exception.Message)}
 if($w.RawContentLength -gt 131072){throw 'Scene manifest response exceeds limit.'}
 $body=if($w.Content -is [byte[]]){[Text.Encoding]::UTF8.GetString($w.Content)}else{[string]$w.Content}
 $d=$body | ConvertFrom-Json
 if($d.encoding -eq 'base64' -and $d.content){
  $body=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([string]$d.content))
  if([Text.Encoding]::UTF8.GetByteCount($body) -gt 65536){throw 'Scene manifest exceeds limit.'}
  $d=$body | ConvertFrom-Json
 }
 if([Text.Encoding]::UTF8.GetByteCount($body) -gt 65536){throw 'Scene manifest exceeds limit.'}
 return (V5-Validate $d)
}
function V5-Matches($path,$a) {
 if(!(Test-Path -LiteralPath $path -PathType Leaf)){return $false}
 if((Get-Item -LiteralPath $path).Length -ne [long]$a.bytes){return $false}
 return ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -ceq $a.sha256)
}
function V5-Files($r) {
 $items=@([pscustomobject]@{name='scene.blend';local=($r.revision+'.blend');meta=$r.blend})
 if($r.audio){$items+= [pscustomobject]@{name='mix.wav';local='mix.wav';meta=$r.audio}}
 if($r.subtitles){$items+= [pscustomobject]@{name='subtitles.srt';local='subtitles.srt';meta=$r.subtitles}}
 return $items
}
function V5-VerifyFiles($dir,$items) {
 foreach($i in $items){if(!(V5-Matches (Join-Path $dir $i.local) $i.meta)){return $false}}
 return $true
}
function V5-Prepare($r,$drive,$cache,$blender) {
 $ErrorActionPreference='Stop'
 if($r.kind -eq 'source'){return (V51-PrepareSource $r $drive $cache $blender)}
 $r=V5-Validate ([pscustomobject]@{schema=1;status='ready';release=$r})
 $items=@(V5-Files $r)
 $parent=Join-Path (Join-Path $cache $r.project) $r.scene
 New-Item -ItemType Directory -Path $parent -Force | Out-Null
 $key=$r.revision+'-'+$r.blend.sha256.Substring(0,16)
 if($r.audio){$key+='-a'+$r.audio.sha256.Substring(0,12)}
 if($r.subtitles){$key+='-s'+$r.subtitles.sha256.Substring(0,12)}
 $target=Join-Path $parent $key
 if(Test-Path -LiteralPath $target){
  if(V5-VerifyFiles $target $items){return [pscustomobject]@{release=$r;root=$target;cached=$true}}
  $target+='-recovered-'+[Guid]::NewGuid().ToString('N').Substring(0,8)
 }
 $stage=Join-Path $parent ('.stage-'+[Guid]::NewGuid().ToString('N'))
 New-Item -ItemType Directory -Path $stage | Out-Null
 try {
  foreach($i in $items){
   $p=Join-Path $stage $i.local
   if($r.source -eq 'drive'){
    if(!$drive -or !(Test-Path -LiteralPath $drive -PathType Container)){throw 'Configure the private Atelier Drive folder first.'}
    $inbox=Join-Path (Join-Path (Join-Path (Join-Path $drive 'RenderBridge-Inbox') $r.project) $r.scene) $r.revision
    $src=Join-Path $inbox $i.name
    if(!(V5-Matches $src $i.meta)){throw ('Drive payload missing, incomplete or changed: '+$i.name+'. Check Drive sync and retry.')}
    Copy-Item -LiteralPath $src -Destination $p
   } else {
    $parts=@($r.project,$r.scene,$r.revision,$i.name)|ForEach-Object {[Uri]::EscapeDataString($_)}
    $url='https://raw.githubusercontent.com/TreyvoPrime/Atelier/'+$r.commit+'/render-bridge/scenes/'+($parts -join '/')
    Invoke-WebRequest -UseBasicParsing -Uri $url -MaximumRedirection 0 -TimeoutSec 300 -OutFile $p
   }
   if(!(V5-Matches $p $i.meta)){throw ('Integrity mismatch: '+$i.name)}
  }
  if(!(V5-VerifyFiles $stage $items)){throw 'Scene staging verification failed.'}
  Move-Item -LiteralPath $stage -Destination $target
  if(!(V5-VerifyFiles $target $items)){throw 'Final scene verification failed.'}
  return [pscustomobject]@{release=$r;root=$target;cached=$false}
 } finally {
  if(Test-Path -LiteralPath $stage){Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue}
 }
}

# Only the fixed source archive and fixed entry point are accepted. No manifest-provided
# command, shell, executable, arguments, URL or post-install hook is interpreted.
# Python source is trusted user-level code, NOT a security sandbox.
function V51-FetchPayload($r,$drive,$name,$meta,$dest) {
 $ErrorActionPreference='Stop'
 if($name -notin @('source.zip','mix.wav','subtitles.srt')){throw 'Unexpected source payload name.'}
 if($r.source -eq 'drive'){
  if(!$drive -or !(Test-Path -LiteralPath $drive -PathType Container)){throw 'Configure the private Atelier Drive folder first.'}
  $src=Join-Path (Join-Path (Join-Path (Join-Path (Join-Path $drive 'RenderBridge-Inbox') $r.project) $r.scene) $r.revision) $name
  if(!(V5-Matches $src $meta)){throw ('Drive payload missing, incomplete or changed: '+$name+'. Retry after Drive sync.')}
  Copy-Item -LiteralPath $src -Destination $dest
 }else{
  $parts=@($r.project,$r.scene,$r.revision,$name)|ForEach-Object {[Uri]::EscapeDataString($_)}
  $url='https://raw.githubusercontent.com/TreyvoPrime/Atelier/'+$r.commit+'/render-bridge/scenes/'+($parts -join '/')
  Invoke-WebRequest -UseBasicParsing -Uri $url -MaximumRedirection 0 -TimeoutSec 300 -OutFile $dest
 }
 if(!(V5-Matches $dest $meta)){throw ('Source payload integrity mismatch: '+$name)}
}
function V51-Extract($archive,$root) {
 $ErrorActionPreference='Stop'
 Add-Type -AssemblyName System.IO.Compression.FileSystem
 $zip=[IO.Compression.ZipFile]::OpenRead($archive)
 try{
  if($zip.Entries.Count -lt 1 -or $zip.Entries.Count -gt 4000){throw 'Source archive entry count exceeds limit.'}
  $seen=@{};$total=[long]0
  foreach($entry in $zip.Entries){
   $name=$entry.FullName
   if($name.EndsWith('/') -or $name.Contains('\') -or $name.Length -gt 180 -or $name -notmatch '^[A-Za-z0-9_ .-]+(/[A-Za-z0-9_ .-]+)*$'){throw 'Unsafe archive member.'}
   foreach($part in $name.Split('/')){
    if($part -eq '.' -or $part -eq '..' -or $part.StartsWith(' ') -or $part.EndsWith(' ') -or $part.EndsWith('.') -or $part -match '^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)'){throw 'Unsafe archive path component.'}
   }
   if($seen.ContainsKey($name) -or (($entry.ExternalAttributes -shr 16) -band 0xF000) -eq 0xA000){throw 'Duplicate or symbolic-link archive member.'}
   $seen[$name]=$true
   if([IO.Path]::GetExtension($name) -notin @('.py','.glb','.gltf','.bin','.json','.png','.jpg','.jpeg','.webp','.wav','.srt','.txt','.obj','.mtl','.exr','.blend')){throw 'Unsupported source file type.'}
   $total+=[long]$entry.Length
   if($entry.Length -gt 268435456 -or $total -gt 536870912){throw 'Expanded archive exceeds size limit.'}
   $dest=[IO.Path]::GetFullPath((Join-Path $root ($name.Replace('/','\'))))
   $prefix=[IO.Path]::GetFullPath($root).TrimEnd('\')+'\'
   if(!$dest.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)){throw 'Archive path escaped staging directory.'}
   New-Item -ItemType Directory -Path (Split-Path -Parent $dest) -Force|Out-Null
   [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,$dest,$false)
  }
 }finally{$zip.Dispose()}
 if(!(Test-Path -LiteralPath (Join-Path $root 'build_scene.py') -PathType Leaf)){throw 'Missing fixed build_scene.py entry point.'}
}
function V513-Phase($percent,$message,$detail='') {
 Write-Progress -Id 51 -Activity 'Preparing latest scene' -Status $message -PercentComplete $percent -CurrentOperation $detail
}
function V51-RunBlender($blender,$argsList,$work,$log,$err,$timeoutMs) {
 $ErrorActionPreference='Stop'
 V514-CheckCancel
 $quoted=@($argsList|ForEach-Object {
  $s=[string]$_
  if($s.Contains('"') -or $s.EndsWith('\')){throw 'Invalid Blender argument.'}
  '"'+$s+'"'
 }) -join ' '
 $isValidation=(Split-Path -Leaf $log) -eq 'validate.log'
 $isProbe=(Split-Path -Leaf $log) -eq 'startup.log'
 $phase=if($isProbe){40}elseif($isValidation){75}else{50}
 $name=if($isProbe){'Testing Blender startup'}elseif($isValidation){'Validating generated Blender scene'}else{'Building scene locally in Blender'}
 $info=New-Object System.Diagnostics.ProcessStartInfo
 $info.FileName=$blender
 $info.Arguments=$quoted
 $info.WorkingDirectory=$work
 $info.UseShellExecute=$false
 $info.CreateNoWindow=$true
 $info.RedirectStandardInput=$true
 $info.RedirectStandardOutput=$true
 $info.RedirectStandardError=$true
 $info.EnvironmentVariables['PYTHONUNBUFFERED']='1'
 $p=New-Object System.Diagnostics.Process
 $p.StartInfo=$info
 $stdout=$null;$stderr=$null;$outTask=$null;$errTask=$null;$started=$false
 $launchLog=$log+'.launch.txt'
 try{
  @('Executable: '+$blender;'Arguments: '+$quoted;'Working directory: '+$work;'Started: '+(Get-Date -Format o)) | Set-Content -LiteralPath $launchLog -Encoding UTF8
  $stdout=New-Object IO.FileStream($log,[IO.FileMode]::Create,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite,1,$true)
  $stderr=New-Object IO.FileStream($err,[IO.FileMode]::Create,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite,1,$true)
  if(!$p.Start()){throw 'Blender process failed to start.'}
  $started=$true
  $p.StandardInput.Close()
  $outTask=$p.StandardOutput.BaseStream.CopyToAsync($stdout)
  $errTask=$p.StandardError.BaseStream.CopyToAsync($stderr)
  Add-Content -LiteralPath $launchLog -Value ('PID: '+$p.Id)
  $watch=[Diagnostics.Stopwatch]::StartNew()
  while(!$p.WaitForExit(1000)){
   V514-CheckCancel
   if($outTask.IsFaulted -or $errTask.IsFaulted){throw 'Blender output capture failed.'}
   if($watch.ElapsedMilliseconds -ge $timeoutMs){throw ($name+' timed out. Launch diagnostics: '+$launchLog)}
   $written=(Get-Item -LiteralPath $log).Length
   V513-Phase $phase ($name+' ('+[int]$watch.Elapsed.TotalSeconds+' s; PID '+$p.Id+'; log '+$written+' bytes)') $log
  }
  $p.WaitForExit()
  if(![Threading.Tasks.Task]::WaitAll([Threading.Tasks.Task[]]@($outTask,$errTask),10000)){throw 'Blender exited but output pipes did not close.'}
  $stdout.Flush();$stderr.Flush()
  Add-Content -LiteralPath $launchLog -Value ('Exit: '+$p.ExitCode+'; stdout '+$stdout.Length+'; stderr '+$stderr.Length)
  V514-CheckCancel
  if($p.ExitCode -ne 0){
   $tail=@(Get-Content -LiteralPath $err -Tail 5 -ErrorAction SilentlyContinue)
   if(!$tail.Count){$tail=@(Get-Content -LiteralPath $log -Tail 5 -ErrorAction SilentlyContinue)}
   throw ($name+' failed; exit '+$p.ExitCode+'. '+($tail -join ' | ')+' Log: '+$log)
  }
 }finally{
  if($started -and !$p.HasExited){try{$p.Kill();$null=$p.WaitForExit(5000)}catch{}}
  if($stdout){$stdout.Dispose()}
  if($stderr){$stderr.Dispose()}
  $p.Dispose()
 }
}
function V51-BuildHandoff($drive,$r,$stage,$status,$message) {
 $ErrorActionPreference='Stop'
 $base=Join-Path (Join-Path (Join-Path (Join-Path $drive 'RenderBridge-BuildReports') $r.project) $r.scene) $r.revision
 $folder=Join-Path $base ((Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+[Guid]::NewGuid().ToString('N').Substring(0,8))
 New-Item -ItemType Directory -Path $folder -Force|Out-Null
 foreach($name in @('startup.log','startup.err.log','startup.log.launch.txt','build.log','build.err.log','build.log.launch.txt','validate.log','validate.err.log','validate.log.launch.txt','qualification.json')){
  $p=Join-Path $stage $name
  if((Test-Path -LiteralPath $p -PathType Leaf) -and (Get-Item -LiteralPath $p).Length -le 10485760){Copy-Item -LiteralPath $p -Destination (Join-Path $folder $name)}
 }
 @{schema=1;project=$r.project;scene=$r.scene;revision=$r.revision;source_sha256=$r.bundle.sha256;status=$status;message=$message}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $folder 'build-status.json') -Encoding UTF8
}
function V51-PrepareSource($r,$drive,$cache,$blender) {
 $ErrorActionPreference='Stop'
 $r=V5-Validate ([pscustomobject]@{schema=2;status='ready';release=$r})
 if(!$blender -or !(Test-Path -LiteralPath $blender -PathType Leaf)){throw 'Select your local Blender installation.'}
 $parent=Join-Path (Join-Path $cache $r.project) $r.scene
 New-Item -ItemType Directory -Path $parent -Force|Out-Null
 $stage=Join-Path $parent ('.source-'+[Guid]::NewGuid().ToString('N'))
 $target=Join-Path $parent ($r.revision+'-'+$r.bundle.sha256.Substring(0,16)+'-'+[Guid]::NewGuid().ToString('N').Substring(0,8))
 New-Item -ItemType Directory -Path $stage|Out-Null
 try{
  $archive=Join-Path $stage 'source.zip';$src=Join-Path $stage 'src';$out=Join-Path $stage 'out'
  V513-Phase 20 ('Fetching source package from '+$r.source) $stage
  V51-FetchPayload $r $drive 'source.zip' $r.bundle $archive
  V513-Phase 35 'Source package verified; extracting files' $stage
  New-Item -ItemType Directory -Path $src|Out-Null
  V51-Extract $archive $src
  V514-CheckCancel
  V513-Phase 40 'Testing Blender startup before building' (Join-Path $stage 'startup.log')
  V51-RunBlender $blender @('--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python-expr',"import sys; print('ATELIER STARTUP OK', flush=True)") $src (Join-Path $stage 'startup.log') (Join-Path $stage 'startup.err.log') 45000
  if(!(Select-String -LiteralPath (Join-Path $stage 'startup.log') -SimpleMatch 'ATELIER STARTUP OK' -Quiet)){throw 'Blender startup probe did not emit its expected marker.'}
  V513-Phase 50 'Building scene locally in Blender' (Join-Path $stage 'build.log')
  V51-RunBlender $blender @('--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python-expr',"import sys; print('ATELIER BUILD START', flush=True)",'--python',(Join-Path $src 'build_scene.py'),'--','--out',$out) $src (Join-Path $stage 'build.log') (Join-Path $stage 'build.err.log') 1800000
  $blend=Join-Path $out 'scene.blend';$qualification=Join-Path $out 'qualification.json'
  if(!(Test-Path -LiteralPath $blend -PathType Leaf) -or (Get-Item -LiteralPath $blend).Length -lt 100){throw 'Build did not create a complete scene.blend.'}
  if(!(Test-Path -LiteralPath $qualification -PathType Leaf) -or (Get-Item -LiteralPath $qualification).Length -gt 2097152){throw 'Build qualification report missing or oversized.'}
  $report=Get-Content -LiteralPath $qualification -Raw|ConvertFrom-Json
  if($null -eq $report -or $report -isnot [pscustomobject]){throw 'Invalid qualification report.'}
  Copy-Item -LiteralPath $qualification -Destination (Join-Path $stage 'qualification.json')
  $check="import bpy; s=bpy.context.scene; assert s.camera is not None and len(s.objects)>0 and s.frame_end>=s.frame_start, 'Invalid render scene'; assert not bpy.data.libraries, 'External linked libraries are not supported'; assert not [i.name for i in bpy.data.images if i.source=='FILE' and not i.packed_file], 'Unpacked external images'; print('RENDER BRIDGE: SCENE REOPEN VERIFIED')"
  V513-Phase 75 'Validating generated Blender scene' (Join-Path $stage 'validate.log')
  V51-RunBlender $blender @('--background','--factory-startup','--disable-autoexec',$blend,'--python-exit-code','1','--python-expr',$check) $src (Join-Path $stage 'validate.log') (Join-Path $stage 'validate.err.log') 300000
  if(!(Select-String -LiteralPath (Join-Path $stage 'validate.log') -SimpleMatch 'RENDER BRIDGE: SCENE REOPEN VERIFIED' -Quiet)){throw 'Scene reopen verification marker missing.'}
  V513-Phase 85 'Scene reopened successfully; verifying final files' $stage
  $local=Join-Path $stage ($r.revision+'.blend')
  Move-Item -LiteralPath $blend -Destination $local
  $meta=[pscustomobject]@{bytes=(Get-Item -LiteralPath $local).Length;sha256=(Get-FileHash -LiteralPath $local -Algorithm SHA256).Hash.ToLowerInvariant()}
  $r|Add-Member -NotePropertyName blend -NotePropertyValue $meta -Force
  if($r.audio){V51-FetchPayload $r $drive 'mix.wav' $r.audio (Join-Path $stage 'mix.wav')}
  if($r.subtitles){V51-FetchPayload $r $drive 'subtitles.srt' $r.subtitles (Join-Path $stage 'subtitles.srt')}
  if(!(V5-VerifyFiles $stage @(V5-Files $r))){throw 'Generated scene verification failed.'}
  # Keep logs, qualification and final scene; never activate or reuse an earlier source build.
  Remove-Item -LiteralPath $src,$out,$archive -Recurse -Force
  Move-Item -LiteralPath $stage -Destination $target
  if(!(V5-VerifyFiles $target @(V5-Files $r))){throw 'Final built scene integrity mismatch.'}
  V513-Phase 95 'Scene qualified; saving build diagnostics to Drive' $target
  try{V51-BuildHandoff $drive $r $target 'qualified' 'Local build and scene reopen passed; rendering next.'}catch{Write-Warning ('Build report Drive handoff failed: '+$_.Exception.Message)}
  return [pscustomobject]@{release=$r;root=$target;cached=$false}
 }catch{
  $message=$_.Exception.Message
  if(Test-Path -LiteralPath $stage){try{V51-BuildHandoff $drive $r $stage 'failed' $message}catch{}}
  if(Test-Path -LiteralPath $target){try{V51-BuildHandoff $drive $r $target 'failed' $message}catch{}}
  throw ('Source build not qualified; no render started. '+$message+' Local diagnostics: '+$stage)
 }
}

function V5-RememberCurrent {
 if(!$state.scene){return}
 $rec=[pscustomobject]@{path=$state.scene;root=$state.root;audio=$state.audio;subtitles=$state.subtitles;production=$state.production;sceneName=$state.sceneName;syncProjectRoot=$state.syncProjectRoot;autoSync=[bool]$state.autoSync}
 $state.sceneRecords=@(@($state.sceneRecords|Where-Object {$_.path -ne $state.scene})+@($rec))
}
function V5-RestoreSelection($path) {
 V5-RememberCurrent
 $rec=@($state.sceneRecords|Where-Object {$_.path -eq $path})|Select-Object -Last 1
 $state.scene=$path
 if($rec){
  foreach($k in @('root','audio','subtitles','production','sceneName','syncProjectRoot','autoSync')){$state[$k]=$rec.$k}
 }else{
  $state.root=Split-Path -Parent $path;$state.audio='';$state.subtitles='';$state.autoSync=$false;$state.syncProjectRoot=''
 }
 $state.lastHandoff=$null
}
function V5-StartLatest {
 if($script:job -or $script:v5Stage){throw 'Finish the current job first.'}
 Find-Blender
 if(!(Exists $state.blender)){throw 'Choose a Blender 4.5 LTS executable first.'}
 $version= & $state.blender --version | Select-Object -First 1
 if($version -notmatch '^Blender 4\.5\.\d+\b'){throw ('Expected Blender 4.5 LTS, found '+$version)}
 if(!(V4-DriveExists) -or !$state.autoSync){throw 'One-time setup: choose your private Atelier Drive folder and enable automatic handoff.'}
 $cache=Join-Path $env:LOCALAPPDATA 'Atelier\RenderBridge\Scenes'
 $module=Join-Path $homeDir 'SceneSync.ps1'
 New-Item -ItemType Directory -Path $cache -Force|Out-Null
 $script:v514CancelPath=Join-Path $cache ('.cancel-'+[Guid]::NewGuid().ToString('N'))
 $script:v5Stage=Start-Job -ArgumentList $module,$state.driveRoot,$cache,$state.blender,$script:v514CancelPath -ScriptBlock {
  param($module,$drive,$cache,$blender,$cancelPath)
  $ErrorActionPreference='Stop'
  . $module
  $script:v514CancelPath=$cancelPath
  V514-CheckCancel
  V513-Phase 5 'Checking GitHub scene announcement'
  $r=V5-ReadChannel
  if(!$r){throw 'GitHub contents API returned an idle scene channel. Nothing was rendered.'}
  V513-Phase 10 ('GitHub confirmed: '+$r.project+' / '+$r.scene+' / '+$r.revision)
  V514-CheckCancel
  $prepared=V5-Prepare $r $drive $cache $blender
  V514-CheckCancel
  $prepared
 }
 $script:v513LastPhase=-1
 $v5Label.Text='Checking GitHub scene announcement...';Log $v5Label.Text
 V5-Lock
}
function V514-RequestCancel {
 if(!$script:v5Stage -or !$script:v514CancelPath){return}
 if(!(V514-Cancelled)){
  [IO.File]::WriteAllText($script:v514CancelPath,'cancel')
  Log 'Cancellation requested; current preparation will stop without rendering.'
 }
}
function V5-Lock {
 if(!$script:v5Stage){return}
 foreach($b in @($actionButtons)+@($applyBtn,$reviewBtn,$driveBtn,$syncBtn,$readBtn,$shotsBtn,$resumeBtn,$pauseBtn,$cancelBtn,$compareBtn)) {if($b){$b.Enabled=$false}}
 if($cancelBtn){$cancelBtn.Text=if(V514-Cancelled){'Cancelling preparation...'}else{'Cancel preparation'};$cancelBtn.Enabled=!(V514-Cancelled)}
}
function V5-Tick {
 if($script:v5Stage -and $script:v5Stage.State -eq 'Running'){
  $records=@($script:v5Stage.ChildJobs | ForEach-Object { $_.Progress } | Where-Object { $_.ActivityId -eq 51 })
  if($records.Count){
   $rec=$records[-1]
   $v5Label.Text=if(V514-Cancelled){'Cancelling preparation...'}else{[string]$rec.StatusDescription}
   if($script:v513LastPhase -ne $rec.PercentComplete){
    $script:v513LastPhase=$rec.PercentComplete
    Log ('Preparation: '+$rec.StatusDescription)
    if($rec.CurrentOperation){Log ('Local diagnostics: '+$rec.CurrentOperation)}
   }
  }
 }
 if($script:v5Stage -and $script:v5Stage.State -in @('Completed','Failed','Stopped')){
  $job=$script:v5Stage;$script:v5Stage=$null
  if($cancelBtn){$cancelBtn.Text='Cancel after frame';$cancelBtn.Enabled=$false}
  try {
   V514-CheckCancel
   $res=Receive-Job $job -ErrorAction Stop | Select-Object -Last 1
   if($job.State -ne 'Completed' -or !$res){throw 'Scene preparation failed. Current scene unchanged.'}
   $r=$res.release;$items=@(V5-Files $r)
   if($r.kind -eq 'source' -and !(Test-Path -LiteralPath (Join-Path $res.root 'qualification.json') -PathType Leaf)){throw 'Source qualification report missing.'}
   if(!(V5-VerifyFiles $res.root $items)){throw 'Scene changed after staging.'}
   $next=Join-Path $res.root ($r.revision+'.blend')
   V5-RememberCurrent
   $state.scene=$next;$state.root=$res.root
   $state.history=@(@($state.history)+@($next)|Select-Object -Unique)
   $state.audio=if($r.audio){Join-Path $res.root 'mix.wav'}else{''}
   $state.subtitles=if($r.subtitles){Join-Path $res.root 'subtitles.srt'}else{''}
   $state.production=$r.project;$state.sceneName=$r.scene;$state.syncProjectRoot=$state.root
   $state.lastOutput='';$state.lastHandoff=$null;$script:pending=$null;$script:lastRender='';$script:syncSummary='';$script:notification=''
   Save-State
   $v5Label.Text='Verified: '+$r.project+' / '+$r.scene+' / '+$r.revision
   Log $v5Label.Text;Refresh-UI
   $script:v5Launch=$true
   try{Render 'full'}finally{$script:v5Launch=$false}
  }catch{$v5Label.Text='Scene / render not started: '+$_.Exception.Message;Log $v5Label.Text;Refresh-UI}
  finally{Remove-Job $job -Force -ErrorAction SilentlyContinue;if($script:v514CancelPath){Remove-Item -LiteralPath $script:v514CancelPath -Force -ErrorAction SilentlyContinue};$script:v514CancelPath=$null}
 }
 if($script:v5Poll -and $script:v5Poll.State -in @('Completed','Failed','Stopped')){
  try {
   $r=Receive-Job $script:v5Poll -ErrorAction Stop | Select-Object -Last 1
   if(!$script:v5Stage -and !$script:job){
    if($r){$v5Label.Text='Available: '+$r.project+' / '+$r.scene+' / '+$r.revision+$(if($r.kind -eq 'source'){' (local source build)'}else{' (packed scene)'})}
    else{$v5Label.Text='Scene channel idle. Local scenes remain available.'}
   }
  }catch{if(!$script:v5Stage -and !$script:job){$v5Label.Text='Scene channel unavailable. Click Render latest to retry.'}}
  finally{Remove-Job $script:v5Poll -Force -ErrorAction SilentlyContinue;$script:v5Poll=$null}
 }
 if($state.autoCheck -and !$script:v5Stage -and !$script:job -and !$script:v5Poll -and (Get-Date) -ge $script:v5Next){
  $script:v5Next=(Get-Date).AddMinutes(3)
  $script:v5Poll=Start-Job -ArgumentList (Join-Path $homeDir 'SceneSync.ps1') -ScriptBlock {param($module);$ErrorActionPreference='Stop';. $module;V5-ReadChannel}
 }
 V5-Lock
}
