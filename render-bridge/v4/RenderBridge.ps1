# Atelier Render Bridge V4 - Windows PowerShell 5.1, no external packages.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$homeDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$statePath = Join-Path $homeDir 'local-settings.json'
$channel = 'https://raw.githubusercontent.com/TreyvoPrime/Atelier/render-bridge-v2/render-bridge/channel.json'
$state = @{ blender=''; scene=''; root=''; audio=''; subtitles=''; history=@(); lastOutput=''; autoCheck=$true; driveRoot=''; autoSync=$false; production='Even Roses Die'; sceneName='Departure'; syncProjectRoot=''; lastHandoff=$null }
if (Test-Path -LiteralPath $statePath) { try { $loaded=Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json; foreach($p in $loaded.PSObject.Properties){if($state.ContainsKey($p.Name)){$state[$p.Name]=$p.Value}} } catch { [System.Windows.Forms.MessageBox]::Show('Settings could not be read. Please select your project again.') | Out-Null } }
$script:job=$null; $script:pending=$null; $script:pendingHash=''; $script:pendingRelease=''; $script:nextScene=''; $script:jobType=''; $script:logFile=''
function Save-State { $state | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $statePath -Encoding UTF8 }
function Pick-File($title,$filter,$start) { $d=New-Object System.Windows.Forms.OpenFileDialog; $d.Title=$title; $d.Filter=$filter; if($start -and (Test-Path -LiteralPath $start -PathType Container)){$d.InitialDirectory=$start}; if($d.ShowDialog() -eq 'OK'){return $d.FileName}; return '' }
function Exists($p) { return ($p -and (Test-Path -LiteralPath $p -PathType Leaf)) }
function Hash($p) { return (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant() }
function Select-Blender { $p=Pick-File 'Select Blender 4.5.3 executable' 'Blender executable|blender.exe' "$env:USERPROFILE\Downloads"; if($p){$state.blender=$p;Save-State;Refresh-UI} }
function Find-Blender {
 if(Exists $state.blender){return}
 $roots=@("$env:ProgramFiles\Blender Foundation", "$env:USERPROFILE\Downloads", "$env:LOCALAPPDATA\Programs\Blender Foundation")
 foreach($r in $roots){if(Test-Path -LiteralPath $r){$hits=@(Get-ChildItem -LiteralPath $r -Filter blender.exe -Recurse -File -ErrorAction SilentlyContinue);$hit=$hits | Where-Object {$_.FullName -match '4\.5\.3'} | Select-Object -First 1;if($hit){$state.blender=$hit.FullName;Save-State;return}}}
 $cmd=Get-Command blender.exe -ErrorAction SilentlyContinue;if($cmd){$state.blender=$cmd.Source;Save-State;return}
}
function Select-Project {
 $p=Pick-File 'Select an Atelier .blend file' 'Blender scene|*.blend' "$env:USERPROFILE\Downloads"; if(!$p){return}
 $script:lastRender='';$script:notification='';$updateLabel.Text='Automatic update checks are on.';if($state.scene -ne $p){$state.autoSync=$false;$state.syncProjectRoot='';$state.lastHandoff=$null;$script:syncSummary=''};$state.scene=$p;$state.root=Split-Path -Parent $p;$state.history=@($p);$state.lastOutput='';$state.audio='';$state.subtitles='';$script:pending=$null
 $audio=Join-Path $state.root 'RC3-mix.wav';$subs=Join-Path $state.root 'Departure-RC3.srt';if(Exists $audio){$state.audio=$audio};if(Exists $subs){$state.subtitles=$subs}
 Save-State;Refresh-UI
}
function Pick-Audio { if(!$state.root){throw 'Select a project first.'};$p=Pick-File 'Select the original mixed WAV' 'WAV audio|*.wav' $state.root;if($p){$state.audio=$p;Save-State;Refresh-UI} }
function Pick-Subs { if(!$state.root){throw 'Select a project first.'};$p=Pick-File 'Select subtitles' 'SRT subtitles|*.srt' $state.root;if($p){$state.subtitles=$p;Save-State;Refresh-UI} }
function Verify-Ready { if(!(Exists $state.scene)){throw 'Select a Blender scene first.'};if(!(Exists $state.blender)){throw 'Select Blender 4.5.3 first.'};if($script:job){throw 'A job is already running.'} }
function Log($message) { $status.Text=$message; $logBox.AppendText("[$(Get-Date -Format HH:mm:ss)] $message`r`n") }
function Error-Dialog($message) { Log $message; [System.Windows.Forms.MessageBox]::Show([string]$message,'Render Bridge', 'OK','Error') | Out-Null }
function Check-Update {
 Verify-Ready; $script:pending=$null;Refresh-UI;Log 'Checking GitHub update channel...'
 # No downloaded scripts, credentials, project files or machine data are sent.
 $r=Invoke-WebRequest -UseBasicParsing -Uri ($channel+'?check='+[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()) -TimeoutSec 20 -MaximumRedirection 0
 if($r.RawContentLength -gt 2500000){throw 'Update channel exceeds size limit.'}
 $d=$r.Content | ConvertFrom-Json;if($d.schema -ne 1){throw 'Unsupported channel schema.'}
 $base=Hash $state.scene; $updates=@($d.releases | Where-Object { $_.base_sha256 -eq $base })
 if($updates.Count -eq 0){Log 'No compatible update published. Your local scene is unchanged.';return}
 $rel=$updates[-1];if($rel.schema -ne 1 -or $rel.release -notmatch '^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$' -or @($rel.operations).Count -eq 0){throw 'Invalid update manifest.'}
 $inbox=Join-Path $state.root 'RenderBridge-Inbox';New-Item -ItemType Directory -Path $inbox -Force | Out-Null
 $file=Join-Path $inbox ($rel.release+'.json');$rel | ConvertTo-Json -Depth 100 | Set-Content -LiteralPath $file -Encoding UTF8
 $script:pending=$file;$script:pendingHash=Hash $file;$script:pendingRelease=[string]$rel.release
 Log ('Update available: '+$rel.release+' ('+@($rel.operations).Count+' operations). Review JSON before applying.');Refresh-UI
}
function Import-Patch {
 Verify-Ready; $p=Pick-File 'Select a local Render Bridge patch' 'JSON patch|*.json' $state.root;if(!$p){return}
 if((Get-Item -LiteralPath $p).Length -gt 2000000){throw 'Patch too large.'};$d=Get-Content -LiteralPath $p -Raw | ConvertFrom-Json
 if($d.schema -ne 1 -or $d.release -notmatch '^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$' -or $d.base_sha256 -ne (Hash $state.scene)){throw 'Invalid patch or wrong base scene.'}
 $script:pending=$p;$script:pendingHash=Hash $p;$script:pendingRelease=[string]$d.release;Log ('Imported patch '+$d.release+'. Review before applying.');Refresh-UI
}
function Quote-Arg([string]$v) { if($v.Contains('"')){throw 'Unsupported quote in path.'};return '"'+$v+'"' }
function Start-Blender($scriptPath,$arguments,$jobName,$logDir) {
 Verify-Ready;New-Item -ItemType Directory -Path $logDir -Force | Out-Null
 $version= & $state.blender --version | Select-Object -First 1;if($version -notmatch '^Blender 4\.5\.3\b'){throw ('Expected Blender 4.5.3, found '+$version)}
 $argsList=@('--background','--disable-autoexec',$state.scene,'--python-exit-code','1','--python',$scriptPath,'--')+@($arguments)
 $quoted=($argsList | ForEach-Object { Quote-Arg ([string]$_) }) -join ' '
 $tag=Get-Date -Format 'yyyyMMdd-HHmmss';$script:logFile=Join-Path $logDir ($jobName+'-'+$tag+'.log');$err=Join-Path $logDir ($jobName+'-'+$tag+'.err.log')
 $script:job=Start-Process -FilePath $state.blender -ArgumentList $quoted -WorkingDirectory $state.root -RedirectStandardOutput $script:logFile -RedirectStandardError $err -PassThru -WindowStyle Minimized
 $script:jobType=$jobName;Log ('Local '+$jobName+' started. Blender PID '+$script:job.Id+'.');Refresh-UI
}
function Apply-Update {
 Verify-Ready;if(!$script:pending){throw 'Check or import an update first.'};if((Hash $script:pending) -ne $script:pendingHash){throw 'Patch changed since review. Import it again.'}
 $d=Get-Content -LiteralPath $script:pending -Raw | ConvertFrom-Json;if($d.base_sha256 -ne (Hash $state.scene)){throw 'Current scene no longer matches update.'}
 $release=$script:pendingRelease;$dir=Join-Path $state.root ('RenderBridge-Revisions\'+$release);$target=Join-Path $dir ($release+'.blend')
 if(Test-Path -LiteralPath $target){throw 'Revision already exists. Use the history selector or a new release ID.'}
 $choice=[System.Windows.Forms.MessageBox]::Show("Apply reviewed data patch $release to a NEW scene?`nYour current .blend stays unchanged.`nSHA-256: $script:pendingHash",'Approve revision','YesNo','Question');if($choice -ne 'Yes'){return}
 $script:nextScene=$target
 Start-Blender (Join-Path $homeDir 'apply_patch.py') @('--patch',$script:pending,'--output',$target,'--hash',$script:pendingHash) 'apply' $dir
}
function Render($mode) {
 Verify-Ready;if(!(Exists $state.audio)){if([System.Windows.Forms.MessageBox]::Show('No external WAV selected. Render without audio?','Audio','YesNo','Question') -ne 'Yes'){return}}
 $hash=Hash $state.scene;$audioHash='noaudio';if(Exists $state.audio){$audioHash=Hash $state.audio};$subHash='nosub';if(Exists $state.subtitles){$subHash=Hash $state.subtitles}
 # Fingerprinted output prevents stale frame reuse across revisions, audio or renderer changes.
 $renderer=Join-Path $homeDir 'render_scene.py';$rendererHash=Hash $renderer
 $key=$hash.Substring(0,16)+'-'+$audioHash.Substring(0,[Math]::Min(8,$audioHash.Length))+'-'+$subHash.Substring(0,[Math]::Min(8,$subHash.Length))+'-'+$rendererHash.Substring(0,8)
 $dir=Join-Path $state.root ('RenderBridge-Output\'+[IO.Path]::GetFileNameWithoutExtension($state.scene)+'-'+$key+'\'+$mode)
 $script:control=Join-Path $dir ('control-'+[Guid]::NewGuid().ToString('N'));New-Item -ItemType Directory -Path $script:control -Force | Out-Null
 $script:lastRender=$mode;$script:syncSummary='';$bar.Value=0;$progressLabel.Text='Loading scene...'
 $argsList=@($mode,'--output',$dir,'--control',$script:control);if(Exists $state.audio){$argsList+=@('--audio',$state.audio)};if($mode -eq 'shots'){$argsList+=@('--ranges',$script:lastRanges)};if(Exists $state.subtitles){$argsList+=@('--subtitles',$state.subtitles)}
 $state.lastOutput=$dir;Save-State;Start-Blender $renderer $argsList $mode $dir
}
function Rollback {
 if($script:job){return};$d=New-Object System.Windows.Forms.Form;$d.Text='Choose existing revision';$d.Size=New-Object Drawing.Size(680,300);$d.StartPosition='CenterParent'
 $list=New-Object System.Windows.Forms.ListBox;$list.Dock='Fill';foreach($p in @($state.history)){if(Exists $p){[void]$list.Items.Add($p)}}
 $ok=New-Object System.Windows.Forms.Button;$ok.Text='Switch to selected revision';$ok.Dock='Bottom';$ok.Height=42;$ok.Add_Click({if($list.SelectedItem){$d.DialogResult='OK';$d.Close()}}.GetNewClosure());$d.Controls.Add($list);$d.Controls.Add($ok)
 if($d.ShowDialog($form) -eq 'OK'){$script:lastRender='';$script:syncSummary='';$script:notification='';$updateLabel.Text='Scene changed. Check GitHub for compatible updates.';$state.scene=[string]$list.SelectedItem;$state.lastOutput='';$script:pending=$null;Save-State;Log 'Switched revision. No files deleted.';Refresh-UI}
}
function Refresh-UI {
 $sceneLabel.Text=if($state.scene){$state.scene}else{'Choose an existing Atelier .blend scene.'};$blenderLabel.Text=if($state.blender){$state.blender}else{'Blender not selected.'};$audioLabel.Text=if($state.audio){'Audio: '+$state.audio}else{'Audio: not selected'}
 $busy=($null -ne $script:job);foreach($b in $actionButtons){$b.Enabled=!$busy};$applyBtn.Enabled=(!$busy -and $null -ne $script:pending);$reviewBtn.Enabled=($null -ne $script:pending);$outBtn.Enabled=($state.lastOutput -and (Test-Path -LiteralPath $state.lastOutput -PathType Container));$logBtn.Enabled=($script:logFile -and (Exists $script:logFile));if($driveBtn){V4-Refresh}
}
$form=New-Object System.Windows.Forms.Form;$form.Text='ATELIER  /  Render Bridge V4';$form.Size=New-Object Drawing.Size(860,960);$form.MinimumSize=New-Object Drawing.Size(860,650);$form.AutoScroll=$true;$form.AutoScrollMinSize=New-Object Drawing.Size(830,875);$form.StartPosition='CenterScreen';$form.Font=New-Object Drawing.Font('Segoe UI',10)
$form.BackColor=[Drawing.Color]::FromArgb(239,243,248)
function Label($text,$x,$y,$w,$h) { $l=New-Object System.Windows.Forms.Label;$l.Text=$text;$l.Location=New-Object Drawing.Point($x,$y);$l.Size=New-Object Drawing.Size($w,$h);$form.Controls.Add($l);return $l }
function Button($text,$x,$y,$w,$handler) { $b=New-Object System.Windows.Forms.Button;$b.Text=$text;$b.Location=New-Object Drawing.Point($x,$y);$b.Size=New-Object Drawing.Size($w,38);$b.Add_Click($handler);$form.Controls.Add($b);return $b }
$title=Label 'ATELIER   /   LOCAL PRODUCTION' 20 14 810 32;$title.Font=New-Object Drawing.Font('Segoe UI',18,[Drawing.FontStyle]::Bold)
$null=Label 'Render Bridge V4 | Local GPU | private Google Drive handoff | data-only updates' 20 49 810 26
$sceneLabel=Label '' 20 84 630 42;$blenderLabel=Label '' 20 132 630 44;$audioLabel=Label '' 20 182 630 36
$chooseBtn=Button 'Choose scene' 660 84 166 {try{Select-Project}catch{Error-Dialog $_.Exception.Message}}
$blendBtn=Button 'Choose Blender' 660 132 166 {try{Select-Blender}catch{Error-Dialog $_.Exception.Message}}
$audioBtn=Button 'Choose WAV' 660 180 166 {try{Pick-Audio}catch{Error-Dialog $_.Exception.Message}}
$checkBtn=Button 'Check GitHub' 20 235 190 {try{Check-Update}catch{Error-Dialog $_.Exception.Message}}
$importBtn=Button 'Import patch' 224 235 190 {try{Import-Patch}catch{Error-Dialog $_.Exception.Message}}
$reviewBtn=Button 'Review JSON' 428 235 190 {try{Start-Process notepad.exe -ArgumentList (Quote-Arg $script:pending)}catch{Error-Dialog $_.Exception.Message}}
$applyBtn=Button 'Apply update' 632 235 194 {try{Apply-Update}catch{Error-Dialog $_.Exception.Message}}
$previewBtn=Button 'Render previews' 20 285 190 {try{Render 'preview'}catch{Error-Dialog $_.Exception.Message}}
$fullBtn=Button 'Render full' 224 285 190 {try{if([System.Windows.Forms.MessageBox]::Show('Render the complete selected scene locally?','Full render','YesNo','Question') -eq 'Yes'){Render 'full'}}catch{Error-Dialog $_.Exception.Message}}
$rollbackBtn=Button 'Revision history' 428 285 190 {try{Rollback}catch{Error-Dialog $_.Exception.Message}}
$outBtn=Button 'Open output' 632 285 194 {try{Invoke-Item -LiteralPath $state.lastOutput}catch{Error-Dialog $_.Exception.Message}}
$subBtn=Button 'Choose subtitles' 20 335 190 {try{Pick-Subs}catch{Error-Dialog $_.Exception.Message}}
$logBtn=Button 'Open job log' 224 335 190 {try{Start-Process notepad.exe -ArgumentList (Quote-Arg $script:logFile)}catch{Error-Dialog $_.Exception.Message}}
$hashBtn=Button 'Copy scene SHA-256' 428 335 190 {try{if(!(Exists $state.scene)){throw 'Choose a scene first.'};$hash=Hash $state.scene;[System.Windows.Forms.Clipboard]::SetText($hash);Log ('Scene hash copied: '+$hash)}catch{Error-Dialog $_.Exception.Message}}
$actionButtons=@($chooseBtn,$blendBtn,$audioBtn,$checkBtn,$importBtn,$previewBtn,$fullBtn,$rollbackBtn,$subBtn,$hashBtn)
$pauseBtn=Button 'Pause after frame' 20 385 190 {try{V3-Command 'pause'}catch{Error-Dialog $_.Exception.Message}}
$resumeBtn=Button 'Resume / retry' 224 385 190 {try{if($script:job){V3-Command 'resume'}elseif($script:lastRender){Render $script:lastRender}}catch{Error-Dialog $_.Exception.Message}}
$cancelBtn=Button 'Cancel after frame' 428 385 190 {try{V3-Command 'cancel'}catch{Error-Dialog $_.Exception.Message}}
$compareBtn=Button 'Compare frames' 632 385 194 {try{V3-Compare}catch{Error-Dialog $_.Exception.Message}}
$readBtn=Button 'Read scene shots' 20 435 190 {try{V3-ReadShots}catch{Error-Dialog $_.Exception.Message}}
$shotsBtn=Button 'Select / render shots' 224 435 190 {try{V3-Shots}catch{Error-Dialog $_.Exception.Message}}
$autoCheck=New-Object System.Windows.Forms.CheckBox;$autoCheck.Text='Auto-check updates';$autoCheck.Checked=[bool]$state.autoCheck;$autoCheck.Location=New-Object Drawing.Point(435,438);$autoCheck.Width=190;$form.Controls.Add($autoCheck);$autoCheck.Add_CheckedChanged({$state.autoCheck=$autoCheck.Checked;Save-State;$updateLabel.Text=if($autoCheck.Checked){'Automatic update checks are on.'}else{'Automatic update checks are off.'}})
$bar=New-Object System.Windows.Forms.ProgressBar;$bar.Location=New-Object Drawing.Point(20,487);$bar.Size=New-Object Drawing.Size(806,20);$form.Controls.Add($bar)
$progressLabel=Label 'No render running' 20 512 806 24
$hardwareLabel=Label 'CPU / GPU / RAM: collecting readings...' 20 539 806 24
$updateLabel=Label 'Automatic update checks are on.' 20 566 806 24
. (Join-Path $homeDir 'v3_controls.ps1')
$pauseBtn.Enabled=$false;$cancelBtn.Enabled=$false;$resumeBtn.Enabled=$false
. (Join-Path $homeDir 'v4_sync.ps1')
$driveBtn=Button 'Drive setup' 20 595 190 {try{V4-Setup}catch{Error-Dialog $_.Exception.Message}}
$syncBtn=Button 'Sync / retry output' 224 595 190 {try{V4-ManualSync}catch{Error-Dialog $_.Exception.Message}}
$driveOpenBtn=Button 'Open Drive folder' 428 595 190 {try{Invoke-Item -LiteralPath $state.driveRoot}catch{Error-Dialog $_.Exception.Message}}
$syncLabel=Label 'Drive handoff not configured' 20 638 806 46
$status=Label 'Ready' 20 690 806 38;$status.ForeColor=[Drawing.Color]::FromArgb(25,87,103)
$logBox=New-Object System.Windows.Forms.TextBox;$logBox.Multiline=$true;$logBox.ReadOnly=$true;$logBox.ScrollBars='Vertical';$logBox.Location=New-Object Drawing.Point(20,730);$logBox.Size=New-Object Drawing.Size(806,130);$logBox.Anchor='Top, Left, Right';$form.Controls.Add($logBox)
$timer=New-Object System.Windows.Forms.Timer;$timer.Interval=1500;$timer.Add_Tick({
 try{V3-Tick;V4-Tick}catch{}
 if($script:job){try{if($script:job.HasExited){$code=$script:job.ExitCode;$type=$script:jobType;$script:job.Dispose();$script:job=$null;if($code -eq 0){if($type -eq 'apply'){if(!(Exists $script:nextScene)){throw 'Blender did not produce a revision.'};$script:lastRender='';$script:syncSummary='';$script:notification='';$updateLabel.Text='Scene changed. Check GitHub for compatible updates.';$state.scene=$script:nextScene;$state.history=@($state.history)+@($state.scene);$state.lastOutput='';$script:pending=$null;Save-State};if($type -eq 'inspect'){Log 'Shot list refreshed. Click Select / render shots.'}elseif($type -eq 'sync'){V4-SyncFinished}else{if($type -ne 'apply'){$bar.Value=100;$progressLabel.Text='Render completed'};Log ($type+' completed successfully. Review the output.');V4-AfterRender $type}}else{if($type -eq 'sync'){$script:syncSummary='Drive handoff failed; retry without rendering.';$syncLabel.Text=$script:syncSummary;Log ('Drive handoff failed (exit '+$code+'). Local videos preserved. Open job log.')}elseif($code -eq 3){$progressLabel.Text='Cancelled. Resume / retry reuses completed frames.';Log 'Render cancelled; completed frames preserved.'}else{$progressLabel.Text='Job stopped; inspect the log.';Log ($type+' failed (exit '+$code+'). Open the job log and corresponding .err.log.')}} ;Refresh-UI}}catch{Error-Dialog $_.Exception.Message;Refresh-UI}}
});$timer.Start()
$form.Add_FormClosing({param($sender,$e) if($script:job){$e.Cancel=$true;[System.Windows.Forms.MessageBox]::Show('A local Blender job is running. Keep Render Bridge open until it finishes.','Active job')|Out-Null}})
$form.Add_Shown({try{Refresh-UI;Log 'Ready. Looking for your existing Blender installation...';Find-Blender;Refresh-UI;Log 'Choose your production once. Future revisions and settings are retained.'}catch{Error-Dialog $_.Exception.Message}})
[void]$form.ShowDialog();$timer.Stop();foreach($j in @($script:metricJob,$script:pollJob)){if($j){Stop-Job $j -ErrorAction SilentlyContinue;Remove-Job $j -Force -ErrorAction SilentlyContinue}}
