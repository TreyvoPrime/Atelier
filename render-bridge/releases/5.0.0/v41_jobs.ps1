# V4.1 job completion: a missing process code is not a failed render.
$script:jobErr='';$script:jobStarted=[DateTime]::MinValue
function V41-Launch($quoted,$work,$log,$err) {
 $script:jobErr=$err;$script:jobStarted=[DateTime]::UtcNow
 if(!(Test-Path -LiteralPath $work -PathType Container)){throw 'Job working folder is missing.'}
 $p=Start-Process -FilePath $state.blender -ArgumentList $quoted -WorkingDirectory $work -RedirectStandardOutput $log -RedirectStandardError $err -PassThru -WindowStyle Minimized
 # Retain the Windows process handle before Blender exits (PowerShell 5.1).
 try{$null=$p.Handle}catch{}
 return $p
}
function V41-RenderEvidence {
 # Each launch uses a new control directory; an old render-report cannot prove success.
 try{
  $p=Get-Content -LiteralPath (Join-Path $script:control 'progress.json') -Raw|ConvertFrom-Json
  if([int]$p.total -le 0 -or $p.done -ne $p.total){return $false}
  # The unique current-job log can confirm finalization if Windows blocked the last atomic progress write.
  if($p.phase -ne 'complete' -and (!(Exists $script:logFile) -or !(Select-String -LiteralPath $script:logFile -SimpleMatch 'Finished. Return the MP4(s) for artistic review.' -Quiet))){return $false}
  $rows=@(Get-Content -LiteralPath (Join-Path $state.lastOutput 'render-report.json') -Raw|ConvertFrom-Json)
  if(!$rows.Count){return $false};$sum=0;$names=@{}
  foreach($r in $rows){$n=[string]$r.output;if($n -notmatch '^[A-Za-z0-9][A-Za-z0-9 _.-]*\.mp4$' -or $n -match '\.working\.' -or $names.ContainsKey($n)){return $false};$names[$n]=$true
   $f=Join-Path $state.lastOutput $n;if(!(Exists $f) -or [long]$r.bytes -lt 100 -or (Get-Item -LiteralPath $f).Length -ne [long]$r.bytes -or [int]$r.last_frame -lt [int]$r.first_frame){return $false};$sum+=[int]$r.last_frame-[int]$r.first_frame+1
  };return ($sum -eq [int]$p.total)
 }catch{return $false}
}
function V41-Completed($type) {
 switch($type){
  'apply' { return ((Exists $script:logFile) -and (Exists $script:nextScene) -and (Get-Item -LiteralPath $script:nextScene).Length -gt 100 -and (Select-String -LiteralPath $script:logFile -SimpleMatch 'RENDER BRIDGE: SAVED' -Quiet)) }
  'inspect' { try{$i=Get-Item -LiteralPath $script:infoFile;if($i.LastWriteTimeUtc -lt $script:jobStarted.AddSeconds(-2)){return $false};$d=Get-Content -LiteralPath $i.FullName -Raw|ConvertFrom-Json;return ($d.source_sha256 -eq (Hash $state.scene))}catch{return $false} }
  'sync' { try{$d=Get-Content -LiteralPath $script:syncStatus -Raw|ConvertFrom-Json;return ($d.phase -eq 'local_ready' -and $d.total -gt 0 -and $d.completed -eq $d.total -and (Exists (Join-Path $d.local_destination 'review-manifest.json')))}catch{return $false} }
  default { if($type -in @('preview','full','shots')){return (V41-RenderEvidence)};return $false }
 }
}
function V41-ErrorLog {
 if(Exists $script:jobErr){Start-Process notepad.exe -ArgumentList (Quote-Arg $script:jobErr)}else{throw 'No stderr log for this job. Open the job log or log folder.'}
}
function V41-FinishJob {
 if(!$script:job -or !$script:job.HasExited){return}
 $p=$script:job;$type=$script:jobType;$code=$null
 try{$p.WaitForExit();$code=$p.ExitCode}catch{}finally{$p.Dispose();$script:job=$null}
 $evidence=V41-Completed $type
 # Never override a known nonzero exit or cancellation. Recover only unknown codes.
 if(($null -eq $code -or $code -eq 0) -and $evidence){
  if($null -eq $code){Log 'Process exit code unavailable; fresh completion evidence verified.'}
  switch($type){
   'apply' {$script:lastRender='';$script:syncSummary='';$script:notification='';$updateLabel.Text='Scene changed. Check GitHub for compatible updates.';$state.scene=$script:nextScene;$state.history=@($state.history)+@($state.scene);$state.lastOutput='';$script:pending=$null;Save-State;Log 'Revision saved and selected.'}
   'inspect' {Log 'Shot list refreshed. Click Select / render shots.'}
   'sync' {V4-SyncFinished}
   default {$bar.Value=100;$progressLabel.Text='Render completed; outputs checked';Log ($type+' completed successfully.');V4-AfterRender $type}
  }
 }elseif($code -eq 3){$progressLabel.Text='Cancelled. Resume / retry reuses completed frames.';Log 'Render cancelled; completed frames preserved.'}
 else{
  $label=if($null -eq $code){'unavailable'}else{[string]$code}
  $progressLabel.Text='Completion not verified. Existing files preserved.'
  if($type -eq 'sync'){$script:syncSummary='Drive handoff not verified; retry without rendering.'}
  Log "$type not verified (exit $label, output evidence $evidence). Logs: $script:logFile | $script:jobErr"
  if(Exists $script:jobErr){$tail=@(Get-Content -LiteralPath $script:jobErr -Tail 10 -ErrorAction SilentlyContinue);if($tail.Count){Log ($tail -join ' | ')}}
 }
 Refresh-UI
}
