param(
  [Parameter(Mandatory=$true)][string]$Path,
  [string]$Language = "en-US"
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech
$full = (Resolve-Path -LiteralPath $Path).Path
$culture = [System.Globalization.CultureInfo]::GetCultureInfo($Language)
$rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine $culture
$rec.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
$rec.SetInputToWaveFile($full)
$result = $rec.Recognize()
$rec.Dispose()
if ($null -eq $result) {
  Write-Output '{"ok":false,"error":"no_speech_recognized"}'
} else {
  [pscustomobject]@{ ok = $true; text = $result.Text; confidence = $result.Confidence; language = $Language } | ConvertTo-Json -Compress
}
