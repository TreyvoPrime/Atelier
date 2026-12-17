# Software updates are distinct from scene-data patches. User approval is mandatory.
$script:bridgeVersion=[version]'5.2.1'
$script:bridgeBase='https://raw.githubusercontent.com/TreyvoPrime/Atelier/render-bridge-v5/render-bridge'
$script:bridgeFiles=@('RenderBridge.ps1','v3_controls.ps1','v4_sync.ps1','v41_jobs.ps1','SceneSync.ps1','BridgeUpdate.ps1','apply_patch.py','render_scene.py','sync_render.py','Start-Render-Bridge.bat','START-HERE.txt','PATCH-PROTOCOL.md','REVIEW-WORKFLOW.md','TEST-REPORT.txt')
function Bridge-Backup($names) {
 $base=Join-Path $homeDir 'BridgeBackups';New-Item -ItemType Directory -Path $base -Force|Out-Null
 $dir=Join-Path $base ((Get-Date -Format 'yyyyMMdd-HHmmss')+'-'+[Guid]::NewGuid().ToString('N').Substring(0,8));New-Item -ItemType Directory -Path $dir|Out-Null
 $missing=@();foreach($n in $names){$p=Join-Path $homeDir $n;if(Exists $p){Copy-Item -LiteralPath $p -Destination (Join-Path $dir $n)}else{$missing+=@($n)}}
 @{files=@($names);missing=@($missing)}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $dir 'backup.json') -Encoding UTF8
 return $dir
}
function Bridge-Restore($dir) {
 $m=Get-Content -LiteralPath (Join-Path $dir 'backup.json') -Raw|ConvertFrom-Json
 foreach($n in @($m.files)){if($n -notin $script:bridgeFiles){throw 'Invalid backup filename.'};if($n -notin @($m.missing) -and !(Exists (Join-Path $dir $n))){throw 'Incomplete backup.'}}
 foreach($n in @($m.files)){if($n -in @($m.missing)){Remove-Item -LiteralPath (Join-Path $homeDir $n) -Force -ErrorAction SilentlyContinue}else{Copy-Item -LiteralPath (Join-Path $dir $n) -Destination (Join-Path $homeDir $n) -Force}}
}
function Bridge-Fetch($relative,$destination) {
 $ErrorActionPreference='Stop'
 $headers=@{'Accept'='application/vnd.github.raw+json';'Cache-Control'='no-cache, no-store, max-age=0';'Pragma'='no-cache';'X-GitHub-Api-Version'='2022-11-28'}
 $uri='https://api.github.com/repos/TreyvoPrime/Atelier/contents/render-bridge/'+$relative+'?ref=render-bridge-v5'
 $r=Invoke-WebRequest -UseBasicParsing -Uri $uri -Headers $headers -UserAgent 'Atelier-RenderBridge/5.2.1' -MaximumRedirection 0 -TimeoutSec 30
 if($r.RawContentLength -gt 3000000){throw 'Software response exceeds size limit.'}
 $body=if($r.Content -is [byte[]]){[Text.Encoding]::UTF8.GetString($r.Content)}else{[string]$r.Content}
 $bytes=$null
 if($body.TrimStart().StartsWith('{')){
  try{$obj=$body|ConvertFrom-Json;if($obj.encoding -eq 'base64' -and $obj.content){$bytes=[Convert]::FromBase64String([string]$obj.content)}}catch{throw 'Invalid GitHub JSON response.'}
 }
 if($destination){
  # Request the raw bytes for file payloads; do not normalize BOM or newlines.
  if($null -ne $bytes){[IO.File]::WriteAllBytes($destination,$bytes)}
  else{
   Invoke-WebRequest -UseBasicParsing -Uri $uri -Headers $headers -UserAgent 'Atelier-RenderBridge/5.2.1' -MaximumRedirection 0 -TimeoutSec 30 -OutFile $destination
  }
 }else{
  if($null -ne $bytes){return [Text.Encoding]::UTF8.GetString($bytes)}
  return $body
 }
}
function Bridge-Check {
 if($script:job -or $script:v5Stage){throw 'Finish the active job before updating Render Bridge.'}
 $body=Bridge-Fetch 'bridge-update.json' $null
 if([Text.Encoding]::UTF8.GetByteCount($body) -gt 65536){throw 'Update manifest too large.'};$m=$body|ConvertFrom-Json
 Log ("Software channel reports "+$m.version+"; installed "+$script:bridgeVersion)
 if($m.schema -ne 1 -or [string]$m.version -notmatch '^\d{1,3}\.\d{1,3}\.\d{1,3}$'){throw 'Invalid software manifest.'};$v=[version]$m.version
 if($v -le $script:bridgeVersion){Log "Render Bridge $script:bridgeVersion is current.";return}
 $seen=@{};$changed=@();$entries=@($m.files);if(!$entries.Count -or $entries.Count -gt $script:bridgeFiles.Count){throw 'Invalid manifest file count.'}
 foreach($f in $entries){$n=[string]$f.name;if($n -cnotin $script:bridgeFiles -or $seen.ContainsKey($n) -or [string]$f.sha256 -notmatch '^[0-9a-f]{64}$' -or [long]$f.bytes -lt 1 -or [long]$f.bytes -gt 2000000){throw 'Invalid manifest entry.'};$seen[$n]=$true;$p=Join-Path $homeDir $n;if(!(Exists $p) -or (Hash $p) -ne $f.sha256){$changed+=@($f)}}
 if(!$changed.Count){Log 'All listed software files already match.';return}
 if(!$seen.ContainsKey('BridgeUpdate.ps1') -or !$seen.ContainsKey('RenderBridge.ps1')){throw 'Release must include versioned updater and application.'}
 $names=@($changed|ForEach-Object {$_.name});$message="Install Render Bridge $v from TreyvoPrime/Atelier?`n`nChanged files: $($names -join ', ')`n`nSettings and production assets are not included. A local backup will be made. Only install if you trust this repository; hashes are not a publisher signature. The application closes afterward."
 if([System.Windows.Forms.MessageBox]::Show($message,'Approve software update','YesNo','Question') -ne 'Yes'){return}
 $stage=Join-Path $homeDir ('BridgeStage-'+[Guid]::NewGuid().ToString('N'));New-Item -ItemType Directory -Path $stage|Out-Null;$backup=$null
 try{
  foreach($f in $changed){$n=[string]$f.name;$dest=Join-Path $stage $n;Bridge-Fetch ('releases/'+$m.version+'/'+$n) $dest;if((Get-Item -LiteralPath $dest).Length -ne [long]$f.bytes -or (Hash $dest) -ne $f.sha256){throw "Integrity mismatch: $n"};if($n.EndsWith('.ps1')){$tokens=$null;$errors=$null;$null=[System.Management.Automation.Language.Parser]::ParseFile($dest,[ref]$tokens,[ref]$errors);if($errors.Count){throw "PowerShell syntax rejected: $n"}}}
  $backup=Bridge-Backup $names
  foreach($n in $names){Copy-Item -LiteralPath (Join-Path $stage $n) -Destination (Join-Path $homeDir $n) -Force}
  foreach($f in $changed){if((Hash (Join-Path $homeDir $f.name)) -ne $f.sha256){throw 'Installed file mismatch.'}}
 }catch{if($backup){Bridge-Restore $backup};throw}finally{Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue}
 [void][System.Windows.Forms.MessageBox]::Show("Installed $v. Backup: $backup`nRestart with Start-Render-Bridge.bat.",'Software update installed');$form.Close()
}
function Bridge-Rollback {
 if($script:job){throw 'Finish the active job first.'};$base=Join-Path $homeDir 'BridgeBackups';if(!(Test-Path -LiteralPath $base)){throw 'No software backup available.'}
 $dir=Get-ChildItem -LiteralPath $base -Directory|Sort-Object Name -Descending|Select-Object -First 1;if(!$dir){throw 'No software backup available.'}
 if([System.Windows.Forms.MessageBox]::Show("Restore most recent software backup?`n$($dir.FullName)`nSettings and scenes stay unchanged.",'Rollback software','YesNo','Question') -ne 'Yes'){return}
 $m=Get-Content -LiteralPath (Join-Path $dir.FullName 'backup.json') -Raw|ConvertFrom-Json;foreach($n in @($m.files)){if($n -notin $script:bridgeFiles){throw 'Invalid backup filename.'}}
 $undo=Bridge-Backup @($m.files);try{Bridge-Restore $dir.FullName}catch{Bridge-Restore $undo;throw};[void][System.Windows.Forms.MessageBox]::Show('Software backup restored. Restart Render Bridge.');$form.Close()
}
