param([switch]$StemsOnly, [string]$OpeningMusic)
if ($OpeningMusic) { $OpeningMusic = (Resolve-Path -LiteralPath $OpeningMusic).Path }
$ErrorActionPreference='Stop'
Push-Location build/radawn-opening
try {
$narrator = 'custom-narrator.mp3'
ffmpeg -hide_banner -loglevel error -y -i $narrator -af 'volume=0.88,adelay=1900:all=1,apad' -ar 48000 -ac 2 -t 30 narration.wav
if ($LASTEXITCODE) { throw 'Narration export failed' }
if (Test-Path vendor.mp3) {
  ffmpeg -hide_banner -loglevel error -y -i vendor.mp3 -af 'highpass=f=150,lowpass=f=4900,volume=0.44,adelay=17400:all=1,apad' -ar 48000 -ac 2 -t 30 market-call.wav
  if ($LASTEXITCODE) { throw 'Market call export failed' }
}
if ($StemsOnly) { return }
@('01-city.mp4','02-civic.mp4','03-market.mp4','04-copper.mp4') | ForEach-Object { "file '$_'" } | Set-Content shots.txt -Encoding ascii
$score = 'score.wav'
if ($OpeningMusic) {
  ffmpeg -hide_banner -loglevel error -y -i $OpeningMusic -af 'volume=0.24,afade=t=in:d=0.7,apad' -ar 48000 -ac 2 -t 30 opening-music.wav
  if ($LASTEXITCODE) { throw 'Opening music export failed' }
  $score = 'opening-music.wav'
}
$media = @('narration.wav',$score,'ambience.wav','effects.wav')
if (Test-Path market-call.wav) { $media += 'market-call.wav' }
$ffInputs = foreach ($stem in $media) { '-i'; $stem }
ffmpeg -hide_banner -loglevel error -y @ffInputs -filter_complex "amix=inputs=$($media.Count):normalize=0,alimiter=limit=.89" -t 30 mix.wav
if ($LASTEXITCODE) { throw 'Mix failed' }
ffmpeg -hide_banner -loglevel error -y -f concat -safe 0 -i shots.txt -i mix.wav -vf 'fade=t=in:d=0.9,fps=24' -c:v libx264 -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart -t 30 Radawn-opening.mp4
if ($LASTEXITCODE) { throw 'Master export failed' }
ffmpeg -hide_banner -loglevel error -y -i Radawn-opening.mp4 -vf 'scale=426:240' -c:v libx264 -crf 24 -c:a aac -movflags +faststart Radawn-preview.mp4
if ($LASTEXITCODE) { throw 'Preview export failed' }

} finally { Pop-Location }

