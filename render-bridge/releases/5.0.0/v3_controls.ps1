# V3 additions. All jobs and control files stay local.
$script:control='';$script:lastRender='';$script:lastRanges='';$script:notification='';$script:pollJob=$null;$script:metricJob=$null;$script:nextPoll=[DateTime]::MinValue;$script:nextMetric=[DateTime]::MinValue
function V3-ReadShots {
 Verify-Ready
 $dir=Join-Path $state.root 'RenderBridge-Info';$script:infoFile=Join-Path $dir 'scene-info.json'
 Start-Blender (Join-Path $homeDir 'render_scene.py') @('inspect','--output',$dir) 'inspect' $dir
}
function V3-Shots {
 Verify-Ready
 $dir=Join-Path $state.root 'RenderBridge-Info';$file=Join-Path $dir 'scene-info.json'
 if(!(Exists $file)){V3-ReadShots;return}
 $info=Get-Content -LiteralPath $file -Raw | ConvertFrom-Json
 if($info.source -ne $state.scene.Replace('\','/') -or $info.source_sha256 -ne (Hash $state.scene)){V3-ReadShots;return}
 $d=New-Object System.Windows.Forms.Form;$d.Text='Select shots / custom range';$d.Size=New-Object Drawing.Size(620,425);$d.StartPosition='CenterParent'
 $l=New-Object System.Windows.Forms.Label;$l.Text="Scene frames $($info.first)-$($info.last) | $($info.fps) FPS. Select shots or enter ranges.";$l.Dock='Top';$l.Height=40
 $list=New-Object System.Windows.Forms.CheckedListBox;$list.Dock='Fill';$list.CheckOnClick=$true
 foreach($shot in @($info.shots)){[void]$list.Items.Add(('{0}-{1}  {2}' -f $shot.first,$shot.last,$shot.name))}
 $panel=New-Object System.Windows.Forms.Panel;$panel.Dock='Bottom';$panel.Height=85
 $custom=New-Object System.Windows.Forms.TextBox;$custom.Location=New-Object Drawing.Point(10,8);$custom.Width=570;$panel.Controls.Add($custom)
 $hint=New-Object System.Windows.Forms.Label;$hint.Text='Optional custom ranges: e.g. 100-200,350-420';$hint.Location=New-Object Drawing.Point(10,33);$hint.Width=400;$panel.Controls.Add($hint)
 $ok=New-Object System.Windows.Forms.Button;$ok.Text='Render selected';$ok.Location=New-Object Drawing.Point(430,37);$ok.Width=150;$ok.DialogResult='OK';$panel.Controls.Add($ok)
 $d.Controls.Add($list);$d.Controls.Add($panel);$d.Controls.Add($l);$d.AcceptButton=$ok
 if($d.ShowDialog($form) -ne 'OK'){return}
 $ranges=@();foreach($item in $list.CheckedItems){$ranges+=([string]$item).Split(' ')[0]}
 if($custom.Text.Trim()){$ranges+=@($custom.Text.Split(',') | ForEach-Object {$_.Trim()})}
 if(!$ranges.Count){return};foreach($r in $ranges){if($r -notmatch '^(\d+)-(\d+)$' -or [int]$Matches[1] -lt $info.first -or [int]$Matches[2] -gt $info.last -or [int]$Matches[1] -gt [int]$Matches[2]){throw "Invalid range: $r"}}
 $script:lastRanges=($ranges | Select-Object -Unique) -join ',';Render 'shots'
}
function V3-Command($what) {
 if(!$script:job -or !$script:control -or $script:jobType -notin @('preview','full','shots')){return}
 $pause=Join-Path $script:control 'pause.flag';$cancel=Join-Path $script:control 'cancel.flag'
 switch($what){'pause'{New-Item -ItemType File -Path $pause -Force|Out-Null;Log 'Pause requested; finishes current frame.'} 'resume'{Remove-Item -LiteralPath $pause -Force -ErrorAction SilentlyContinue;Log 'Resuming...'} 'cancel'{New-Item -ItemType File -Path $cancel -Force|Out-Null;Remove-Item -LiteralPath $pause -Force -ErrorAction SilentlyContinue;Log 'Cancel requested; cached frames will remain.'}}
}
function V3-Compare {
 if(!$state.root){throw 'Choose a scene first.'}
 $a=Pick-File 'Select an older rendered frame' 'Rendered images|*.jpg;*.png' $state.root;if(!$a){return}
 $b=Pick-File 'Select the matching newer frame' 'Rendered images|*.jpg;*.png' $state.root;if(!$b){return}
 $d=New-Object System.Windows.Forms.Form;$d.Text='Atelier revision comparison';$d.Size=New-Object Drawing.Size(1200,650);$d.StartPosition='CenterParent'
 $grid=New-Object System.Windows.Forms.TableLayoutPanel;$grid.Dock='Fill';$grid.ColumnCount=2;$grid.RowCount=2
 foreach($p in @($a,$b)){[void]$grid.ColumnStyles.Add((New-Object System.Windows.Forms.ColumnStyle('Percent',50)))}
 [void]$grid.RowStyles.Add((New-Object System.Windows.Forms.RowStyle('Absolute',45)));[void]$grid.RowStyles.Add((New-Object System.Windows.Forms.RowStyle('Percent',100)))
 $images=@();$i=0;try{foreach($p in @($a,$b)){$label=New-Object System.Windows.Forms.Label;$label.Dock='Fill';$label.Text=$p;$grid.Controls.Add($label,$i,0);$box=New-Object System.Windows.Forms.PictureBox;$box.Dock='Fill';$box.SizeMode='Zoom';$img=[Drawing.Image]::FromFile($p);$images+=@($img);$box.Image=$img;$grid.Controls.Add($box,$i,1);$i++};$d.Controls.Add($grid);[void]$d.ShowDialog($form)}finally{$d.Dispose();foreach($img in $images){$img.Dispose()}}
}
function V3-Tick {
 # Render progress from an atomic local status file. Never estimate until frames have completed.
 if($script:job -and $script:control -and $script:jobType -in @('preview','full','shots')){try{$p=Join-Path $script:control 'progress.json';if(Exists $p){$r=Get-Content -LiteralPath $p -Raw|ConvertFrom-Json;$bar.Value=[Math]::Max(0,[Math]::Min(100,[int]$r.percent));$eta=if($null -ne $r.eta_seconds){[TimeSpan]::FromSeconds([double]$r.eta_seconds).ToString('hh\:mm\:ss')}else{'calculating'};$progressLabel.Text="$($r.phase) | $($r.shot) | $($r.done)/$($r.total) frames | render ETA: $eta"}}catch{}}
 if($script:metricJob -and $script:metricJob.State -in @('Completed','Failed','Stopped')){try{$m=Receive-Job $script:metricJob -ErrorAction SilentlyContinue|Select-Object -Last 1;if($m){$hardwareLabel.Text=$m}}finally{Remove-Job $script:metricJob -Force;$script:metricJob=$null}}
 if(!$script:metricJob -and (Get-Date) -ge $script:nextMetric){$script:nextMetric=(Get-Date).AddSeconds(8);$script:metricJob=Start-Job -ScriptBlock {
  $cpu='N/A';$ram='N/A';$gpu='N/A';try{$cpu=(Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'" -ErrorAction Stop).PercentProcessorTime.ToString()+'%'}catch{}
  try{$os=Get-CimInstance Win32_OperatingSystem -ErrorAction Stop;$ram=('{0:F1}/{1:F1} GB' -f (($os.TotalVisibleMemorySize-$os.FreePhysicalMemory)/1MB),($os.TotalVisibleMemorySize/1MB))}catch{}
  try{$g=Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine -ErrorAction Stop;$eng=@{};foreach($row in $g){if($row.Name -match '(luid_.*_phys_\d+_eng_\d+_engtype_(.+))$'){$k=$Matches[1];if(!$eng.ContainsKey($k)){$eng[$k]=0.0};$eng[$k]+=[double]$row.UtilizationPercentage}};$three=@($eng.GetEnumerator()|Where-Object {$_.Key -match '_engtype_3D$'}|ForEach-Object {[Math]::Min(100,$_.Value)});$compute=@($eng.GetEnumerator()|Where-Object {$_.Key -match '_engtype_Compute'}|ForEach-Object {[Math]::Min(100,$_.Value)});if($three.Count){$gpu=('3D {0:F0}%' -f (($three|Measure-Object -Maximum).Maximum));if($compute.Count){$gpu+=(' / compute {0:F0}%' -f (($compute|Measure-Object -Maximum).Maximum))}}}catch{}
  "CPU $cpu  |  RAM $ram  |  GPU $gpu"
 }}
 if($script:pollJob -and $script:pollJob.State -in @('Completed','Failed','Stopped')){try{$result=Receive-Job $script:pollJob -ErrorAction SilentlyContinue|Select-Object -Last 1;if($result -and $result.scene -eq $state.scene -and !$script:pending -and !$script:job -and $result.release -and $result.release -ne $script:notification){$script:notification=$result.release;$updateLabel.Text='Update available: '+$result.release+' | Click Check GitHub to review.';Log $updateLabel.Text}}finally{Remove-Job $script:pollJob -Force;$script:pollJob=$null}}
 if($autoCheck.Checked -and !$script:pollJob -and !$script:job -and !$script:pending -and (Exists $state.scene) -and (Get-Date) -ge $script:nextPoll){$script:nextPoll=(Get-Date).AddMinutes(2);$script:pollJob=Start-Job -ArgumentList $channel,$state.scene -ScriptBlock {param($url,$scene)
  try{[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12;$r=Invoke-WebRequest -UseBasicParsing -Uri ($url+'?check='+[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()) -TimeoutSec 15 -MaximumRedirection 0;if($r.RawContentLength -gt 2500000){return};$d=$r.Content|ConvertFrom-Json;if($d.schema -ne 1){return};$h=(Get-FileHash -LiteralPath $scene -Algorithm SHA256).Hash.ToLowerInvariant();$rel=@($d.releases|Where-Object {$_.base_sha256 -eq $h})|Select-Object -Last 1;if($rel){[pscustomobject]@{scene=$scene;release=[string]$rel.release}}}catch{}
 }}
 $running=($script:job -and $script:jobType -in @('preview','full','shots'));$pauseBtn.Enabled=[bool]$running;$cancelBtn.Enabled=[bool]$running;$resumeBtn.Enabled=[bool]($running -or (!$script:job -and $script:lastRender));$shotsBtn.Enabled=!$script:job;$readBtn.Enabled=!$script:job;$compareBtn.Enabled=!$script:job
}
