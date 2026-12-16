# Render Bridge 5: immutable full-scene delivery. No remote script execution.
$script:v5Channel='https://raw.githubusercontent.com/TreyvoPrime/Atelier/render-bridge-v5/render-bridge/scene-channel.json'
$script:v5Poll=$null
$script:v5Stage=$null
$script:v5Next=[DateTime]::MinValue
$script:v5Launch=$false
function V5-Name($v) {
 if($v -isnot [string] -or $v -notmatch '^[A-Za-z0-9][A-Za-z0-9 _-]{0,63}$' -or $v.EndsWith(' ') -or $v -match '^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])$'){throw 'Invalid scene channel name.'}
 return $v
}
function V5-Artifact($a,$limit) {
 if(!$a -or $a.sha256 -isnot [string] -or $a.sha256 -cnotmatch '^[0-9a-f]{64}$' -or ($a.bytes -isnot [int] -and $a.bytes -isnot [long]) -or $a.bytes -lt 1 -or $a.bytes -gt $limit){throw 'Invalid artifact hash or byte count.'}
}
function V5-Validate($d) {
 if(!$d -or $d.schema -ne 1 -or $d.status -notin @('idle','ready')){throw 'Invalid scene channel schema.'}
 if($d.status -eq 'idle'){return}
 $r=$d.release
 if(!$r){throw 'Missing scene release.'}
 $null=V5-Name $r.project;$null=V5-Name $r.scene;$null=V5-Name $r.revision
 if($r.source -notin @('drive','github')){throw 'Unsupported delivery source.'}
 if($r.source -eq 'github' -and ($r.commit -isnot [string] -or $r.commit -cnotmatch '^[0-9a-f]{40}$')){throw 'GitHub payload must pin a commit.'}
 if($r.packed -ne $true -or $r.packed -isnot [bool]){throw 'Only self-contained packed scenes are supported.'}
 V5-Artifact $r.blend 2147483648
 if($r.audio){V5-Artifact $r.audio 1073741824}
 if($r.subtitles){V5-Artifact $r.subtitles 10485760}
 return $r
}
function V5-ReadChannel {
 $ErrorActionPreference='Stop'
 [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
 $w=Invoke-WebRequest -UseBasicParsing -Uri ($script:v5Channel+'?check='+[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()) -MaximumRedirection 0 -TimeoutSec 20
 if($w.RawContentLength -gt 65536){throw 'Scene manifest exceeds limit.'}
 $d=$w.Content | ConvertFrom-Json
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
function V5-Prepare($r,$drive,$cache) {
 $ErrorActionPreference='Stop'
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
 $script:v5Stage=Start-Job -ArgumentList $module,$state.driveRoot,$cache -ScriptBlock {
  param($module,$drive,$cache)
  $ErrorActionPreference='Stop'
  . $module
  $r=V5-ReadChannel
  if(!$r){throw 'No scene release published. Nothing was rendered.'}
  V5-Prepare $r $drive $cache
 }
 $v5Label.Text='Checking GitHub and preparing verified scene...';Log $v5Label.Text
 V5-Lock
}
function V5-Lock {
 if(!$script:v5Stage){return}
 foreach($b in @($actionButtons)+@($applyBtn,$reviewBtn,$driveBtn,$syncBtn,$readBtn,$shotsBtn,$resumeBtn,$pauseBtn,$cancelBtn,$compareBtn)) {if($b){$b.Enabled=$false}}
}
function V5-Tick {
 if($script:v5Stage -and $script:v5Stage.State -in @('Completed','Failed','Stopped')){
  $job=$script:v5Stage;$script:v5Stage=$null
  try {
   $res=Receive-Job $job -ErrorAction Stop | Select-Object -Last 1
   if($job.State -ne 'Completed' -or !$res){throw 'Scene preparation failed. Current scene unchanged.'}
   $r=$res.release;$items=@(V5-Files $r)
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
  finally{Remove-Job $job -Force -ErrorAction SilentlyContinue}
 }
 if($script:v5Poll -and $script:v5Poll.State -in @('Completed','Failed','Stopped')){
  try {
   $r=Receive-Job $script:v5Poll -ErrorAction Stop | Select-Object -Last 1
   if(!$script:v5Stage -and !$script:job){
    if($r){$v5Label.Text='Available: '+$r.project+' / '+$r.scene+' / '+$r.revision}
    else{$v5Label.Text='Scene channel idle. Local scenes remain available.'}
   }
  }catch{if(!$script:v5Stage -and !$script:job){$v5Label.Text='Scene channel unavailable. Click Render latest to retry.'}}
  finally{Remove-Job $script:v5Poll -Force -ErrorAction SilentlyContinue;$script:v5Poll=$null}
 }
 if($state.autoCheck -and !$script:v5Stage -and !$script:job -and !$script:v5Poll -and (Get-Date) -ge $script:v5Next){
  $script:v5Next=(Get-Date).AddMinutes(1)
  $script:v5Poll=Start-Job -ArgumentList (Join-Path $homeDir 'SceneSync.ps1') -ScriptBlock {param($module);$ErrorActionPreference='Stop';. $module;V5-ReadChannel}
 }
 V5-Lock
}
