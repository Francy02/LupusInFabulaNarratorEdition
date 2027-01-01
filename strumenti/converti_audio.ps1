# Converte file audio con i codec di Windows: converti_audio.ps1 ingresso uscita(.wav o .mp3)
# oppure tanti in una volta sola: converti_audio.ps1 -Elenco lista.txt   (una coppia per riga: ingresso|uscita)
param([string]$Da, [string]$A, [string]$Elenco)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFolder, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Transcoding.MediaTranscoder, Windows.Media, ContentType = WindowsRuntime]
$null = [Windows.Media.MediaProperties.MediaEncodingProfile, Windows.Media, ContentType = WindowsRuntime]
$metodi = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
$opT = $metodi | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
$azP = $metodi | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncActionWithProgress`1' } | Select-Object -First 1
function Wait-Op($op, $tipo) { $t = $opT.MakeGenericMethod($tipo).Invoke($null, @($op)); $t.Wait(); $t.Result }
function Convert-Audio([string]$Da, [string]$A) {
  $Da = [IO.Path]::GetFullPath($Da); $A = [IO.Path]::GetFullPath($A)
  $f = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Da)) ([Windows.Storage.StorageFile])
  $c = Wait-Op ([Windows.Storage.StorageFolder]::GetFolderFromPathAsync((Split-Path $A))) ([Windows.Storage.StorageFolder])
  $u = Wait-Op ($c.CreateFileAsync((Split-Path $A -Leaf), 'ReplaceExisting')) ([Windows.Storage.StorageFile])
  if ($A -like '*.wav') { $p = [Windows.Media.MediaProperties.MediaEncodingProfile]::CreateWav('High'); $p.Audio.SampleRate = 44100; $p.Audio.ChannelCount = 2; $p.Audio.BitsPerSample = 16; $p.Audio.Bitrate = 1411200 }
  else { $p = [Windows.Media.MediaProperties.MediaEncodingProfile]::CreateMp3('Medium'); $p.Audio.Bitrate = 128000 }
  $r = Wait-Op ((New-Object Windows.Media.Transcoding.MediaTranscoder).PrepareFileTranscodeAsync($f, $u, $p)) ([Windows.Media.Transcoding.PrepareTranscodeResult])
  if (-not $r.CanTranscode) { throw "Conversione non possibile: $($r.FailureReason)" }
  $azP.MakeGenericMethod([double]).Invoke($null, @($r.TranscodeAsync())).Wait()
}
if ($Elenco) { foreach ($riga in [IO.File]::ReadAllLines($Elenco)) { $d, $u = $riga.Split('|'); Convert-Audio $d $u } } else { Convert-Audio $Da $A }
