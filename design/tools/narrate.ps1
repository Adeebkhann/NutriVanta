Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voices = $s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name }
Write-Output ("voices: " + ($voices -join ', '))
$pick = $voices | Where-Object { $_ -match 'Zira|Aria|Heera|Neha|Ravi|David' } | Select-Object -First 1
if ($pick) { $s.SelectVoice($pick) }
$s.Rate = 2
$i = 0
Get-Content -Encoding UTF8 "$PSScriptRoot\lines.txt" | ForEach-Object {
  $s.SetOutputToWaveFile("$PSScriptRoot\l$i.wav"); $s.Speak($_); $s.SetOutputToNull(); $i++ }
Write-Output "done $i"
