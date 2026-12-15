# V4 private Drive handoff. No OAuth credentials, public sharing or remote execution.
$script:syncStatus='';$script:syncSummary=''
function V4-DriveExists { return [bool]($state.driveRoot -and (Test-Path -LiteralPath $state.driveRoot -PathType Container) -and ((Split-Path -Leaf $state.driveRoot) -eq 'Atelier')) }
function V4-DetectDrive {
 $candidates=@();foreach($d in @(Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue)){$candidates+=Join-Path $d.Root 'My Drive\Atelier';$candidates+=Join-Path $d.Root 'Google Drive\My Drive\Atelier'}
 $candidates+=@("$env:USERPROFILE\Google Drive\My Drive\Atelier","$env:USERPROFILE\Google Drive\Atelier","$env:USERPROFILE\My Drive\Atelier")
 return @($candidates|Where-Object {Test-Path -LiteralPath $_ -PathType Container}|Select-Object -Unique)
}
function V4-Setup {
 if($script:job){throw 'Finish the current job first.'}
 $d=New-Object System.Windows.Forms.Form;$d.Text='Private Google Drive review handoff';$d.Size=New-Object Drawing.Size(720,360);$d.StartPosition='CenterParent';$d.Font=New-Object Drawing.Font('Segoe UI',10)
 $hint=New-Object System.Windows.Forms.Label;$hint.Text='Select the existing Atelier folder in Google Drive for desktop. Only completed MP4s, contact sheets and review reports will be copied.';$hint.Location=New-Object Drawing.Point(14,12);$hint.Size=New-Object Drawing.Size(675,48);$d.Controls.Add($hint)
 $path=New-Object System.Windows.Forms.TextBox;$path.Location=New-Object Drawing.Point(14,70);$path.Width=540;$path.Text=$state.driveRoot;$d.Controls.Add($path)
 if(!$path.Text){$hits=@(V4-DetectDrive);if($hits.Count -eq 1){$path.Text=$hits[0]}}
 $browse=New-Object System.Windows.Forms.Button;$browse.Text='Browse...';$browse.Location=New-Object Drawing.Point(565,67);$browse.Size=New-Object Drawing.Size(125,30);$d.Controls.Add($browse)
 $browse.Add_Click({$f=New-Object System.Windows.Forms.FolderBrowserDialog;$f.Description='Choose the existing Atelier folder inside your Google Drive';$f.ShowNewFolderButton=$false;if($path.Text -and (Test-Path -LiteralPath $path.Text -ErrorAction SilentlyContinue)){$f.SelectedPath=$path.Text};if($f.ShowDialog() -eq 'OK'){$path.Text=$f.SelectedPath};$f.Dispose()}.GetNewClosure())
 $pLabel=New-Object System.Windows.Forms.Label;$pLabel.Text='Production / project';$pLabel.Location=New-Object Drawing.Point(14,115);$pLabel.Width=220;$d.Controls.Add($pLabel)
 $project=New-Object System.Windows.Forms.TextBox;$project.Location=New-Object Drawing.Point(240,112);$project.Width=450;$project.Text=$state.production;$d.Controls.Add($project)
 $sLabel=New-Object System.Windows.Forms.Label;$sLabel.Text='Scene / episode';$sLabel.Location=New-Object Drawing.Point(14,155);$sLabel.Width=220;$d.Controls.Add($sLabel)
 $scene=New-Object System.Windows.Forms.TextBox;$scene.Location=New-Object Drawing.Point(240,152);$scene.Width=450;$scene.Text=$state.sceneName;$d.Controls.Add($scene)
 $auto=New-Object System.Windows.Forms.CheckBox;$auto.Text='Automatically hand off completed renders to this folder';$auto.Location=New-Object Drawing.Point(14,198);$auto.Width=660;$auto.Checked=[bool]$state.autoSync;$d.Controls.Add($auto)
 $notice=New-Object System.Windows.Forms.Label;$notice.Text='Drive for desktop handles cloud upload. Render Bridge cannot confirm remote upload. Do not choose a publicly shared folder.';$notice.Location=New-Object Drawing.Point(14,232);$notice.Size=New-Object Drawing.Size(670,42);$d.Controls.Add($notice)
 $ok=New-Object System.Windows.Forms.Button;$ok.Text='Save';$ok.Location=New-Object Drawing.Point(550,280);$ok.Size=New-Object Drawing.Size(140,32);$ok.DialogResult='OK';$d.Controls.Add($ok);$d.AcceptButton=$ok
 if($d.ShowDialog($form) -ne 'OK'){$d.Dispose();return}
 try{$p=$path.Text.Trim().Trim('"');if(!$p -or !(Test-Path -LiteralPath $p -PathType Container) -or (Split-Path -Leaf $p.TrimEnd('\')) -ne 'Atelier'){throw 'Choose your existing Google Drive Atelier folder, not its parent.'};if(!$project.Text.Trim() -or !$scene.Text.Trim()){throw 'Enter a production and scene name.'}
 $state.driveRoot=(Get-Item -LiteralPath $p).FullName;$state.production=$project.Text.Trim();$state.sceneName=$scene.Text.Trim();$state.autoSync=$auto.Checked;$state.syncProjectRoot=$state.root;$script:syncSummary='';Save-State;V4-Refresh;Log 'Private Drive handoff configured. Google Drive desktop handles cloud transfer.'}finally{$d.Dispose()}
}
function V4-Refresh {
 if(!$script:job -and $script:syncSummary){$syncLabel.Text=$script:syncSummary}else{$syncLabel.Text=if(V4-DriveExists){if($state.autoSync -and $state.syncProjectRoot -eq $state.root){'Drive: automatic handoff enabled | '+$state.production+' / '+$state.sceneName}else{'Drive: configured | auto-sync off or project needs confirmation'}}else{'Drive: not configured. Click Drive setup.'}}
 $driveBtn.Enabled=!$script:job;$syncBtn.Enabled=(!$script:job -and (V4-DriveExists));$driveOpenBtn.Enabled=(V4-DriveExists)
}
function V4-StartSync($context) {
 Verify-Ready;if(!(V4-DriveExists)){throw 'Configure your existing Atelier Drive folder first.'}
 if(!(Test-Path -LiteralPath (Join-Path $context.output 'render-report.json') -PathType Leaf)){throw 'This output folder has no render-report.json.'}
 if($context.project -ne $state.production -or $context.sceneName -ne $state.sceneName){throw 'The saved handoff belongs to another production. Configure the correct project or choose its report manually.'}
 $script:syncStatus=Join-Path $context.output ('handoff-'+[Guid]::NewGuid().ToString('N')+'.json')
 $a=@('--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',(Join-Path $homeDir 'sync_render.py'),'--','--source',$context.output,'--drive',$state.driveRoot,'--project',$context.project,'--scene',$context.sceneName,'--revision',$context.revision,'--mode',$context.mode,'--status',$script:syncStatus)
 if($context.sha){$a+=@('--scene-sha',$context.sha)};if($context.ranges){$a+=@('--expected-ranges',$context.ranges)};if($context.expectAudio){$a+='--expect-audio'}
 $argsQuoted=($a|ForEach-Object {Quote-Arg ([string]$_)}) -join ' '
 $tag=Get-Date -Format 'yyyyMMdd-HHmmss';$script:logFile=Join-Path $context.output ('sync-'+$tag+'.log');$err=Join-Path $context.output ('sync-'+$tag+'.err.log')
 $state.lastHandoff=$context;Save-State
 $script:job=V41-Launch $argsQuoted $context.output $script:logFile $err
 $script:jobType='sync';$script:syncSummary='';$syncLabel.Text='Preparing private review handoff...';Log 'Validating and copying completed renders to Google Drive folder.';Refresh-UI
}
function V4-AfterRender($type) {
 if($type -notin @('preview','full','shots')){return}
 $ranges='';if($type -eq 'shots'){$ranges=(@($script:lastRanges.Split(',')|Select-Object -Unique) -join ',')}
 $context=@{output=$state.lastOutput;revision=[IO.Path]::GetFileNameWithoutExtension($state.scene);sha=(Hash $state.scene);project=$state.production;sceneName=$state.sceneName;mode=$type;ranges=$ranges;expectAudio=[bool](Exists $state.audio)}
 $state.lastHandoff=$context;Save-State
 if($state.autoSync -and $state.syncProjectRoot -eq $state.root -and (V4-DriveExists)){try{V4-StartSync $context}catch{Log ('Render saved locally; Drive handoff could not start: '+$_.Exception.Message)}}else{Log 'Render saved locally. Configure Drive / Sync output to hand it off.'}
}
function V4-ManualSync {
 Verify-Ready;if(!(V4-DriveExists)){throw 'Configure Drive first.'}
 if($state.lastHandoff -and (Test-Path -LiteralPath (Join-Path $state.lastHandoff.output 'render-report.json') -PathType Leaf) -and $state.lastHandoff.project -eq $state.production -and $state.lastHandoff.sceneName -eq $state.sceneName){
 $ans=[System.Windows.Forms.MessageBox]::Show("Retry last completed handoff?`n$($state.lastHandoff.output)`nChoose No to select another report folder.",'Sync completed output','YesNoCancel','Question');if($ans -eq 'Cancel'){return};if($ans -eq 'Yes'){V4-StartSync $state.lastHandoff;return}}
 $p='';if($state.lastOutput){$candidate=Join-Path $state.lastOutput 'render-report.json';if(Exists $candidate){$ans=[System.Windows.Forms.MessageBox]::Show("Recover last output without rerendering?`n$candidate`nChoose No to browse another report.",'Recover completed output','YesNoCancel','Question');if($ans -eq 'Cancel'){return};if($ans -eq 'Yes'){$p=$candidate}}}
 if(!$p){$p=Pick-File 'Choose render-report.json from a completed output folder' 'Render report|render-report.json' $state.lastOutput};if(!$p){return}
 $rev=[IO.Path]::GetFileNameWithoutExtension($state.scene)
 $ans=[System.Windows.Forms.MessageBox]::Show("Copy only the report-listed MP4s to Drive under $($state.production) / $($state.sceneName) / $rev?`nConfirm they belong to this revision. Imported reports are not proof of a complete scene.",'Approve manual handoff','YesNo','Question');if($ans -ne 'Yes'){return}
 $context=@{output=(Split-Path -Parent $p);revision=$rev;sha='';project=$state.production;sceneName=$state.sceneName;mode='import';ranges='';expectAudio=$false};V4-StartSync $context
}
function V4-Tick {
 if($script:job -and $script:jobType -eq 'sync' -and (Exists $script:syncStatus)){try{$r=Get-Content -LiteralPath $script:syncStatus -Raw|ConvertFrom-Json;$syncLabel.Text="Drive handoff: $($r.phase) | $($r.completed)/$($r.total) clips $($r.current)"}catch{}}
}
function V4-SyncFinished {
 $r=Get-Content -LiteralPath $script:syncStatus -Raw|ConvertFrom-Json;if($r.phase -ne 'local_ready'){throw 'Handoff did not complete. Review log and retry.'}
 $script:syncSummary='Handoff copied locally; Google Drive desktop is responsible for cloud upload.';$syncLabel.Text=$script:syncSummary;Log ('Review bundle ready in local Drive: '+$r.local_destination);Log 'After Drive finishes syncing, tell ChatGPT: review latest render, or request latest videos.'
}
