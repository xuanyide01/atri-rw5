param(
  [string]$Mode = 'scripts',
  [string]$Names = ''
)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$garbro = 'D:\codex\移植项目\shinuyakata-rw5\研究\GARbro'
$cxScheme = 'D:\codex\移植项目\_跨项目记录\共享开发工具\atri-tools\atri-cx-scheme.json'
$manifest = Join-Path $root 'probe\extraction-manifest.json'
$outDir = Join-Path $root 'probe\extracted'
[Reflection.Assembly]::LoadFrom((Join-Path $garbro 'GameRes.dll')) | Out-Null
[Reflection.Assembly]::LoadFrom((Join-Path $garbro 'ArcFormats.dll')) | Out-Null
Add-Type -Path (Join-Path $PSScriptRoot 'extract-hd.cs') -ReferencedAssemblies @(
  (Join-Path $garbro 'GameRes.dll'),
  (Join-Path $garbro 'ArcFormats.dll'),
  'System.Core',
  'System.Web.Extensions',
  'System.IO.Compression'
)
[ExtractHd]::Run('G:\SteamLibrary\steamapps\common\ATRI -My Dear Moments-', $manifest, $cxScheme, $outDir, $Mode, $Names)
