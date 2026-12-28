param([Parameter(Mandatory=$true)][string]$Game)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
$exe=Join-Path $PSScriptRoot '..\dist\WarbandQoL-Setup.exe'
$asm=[Reflection.Assembly]::LoadFile((Resolve-Path $exe).Path)
$dir=Join-Path ([IO.Path]::GetTempPath()) ('Warband QoL '+[guid]::NewGuid().ToString())
$module=Join-Path $dir 'Modules\Pendor Enhanced'
New-Item -ItemType Directory -Path $module | Out-Null
$stock=Join-Path $dir 'mb_warband_wse2_x64.exe'
Copy-Item -LiteralPath (Join-Path $Game 'mb_warband_wse2_x64.exe') -Destination $stock
New-Item -ItemType File -Path (Join-Path $module 'module.ini') | Out-Null
$form=[Activator]::CreateInstance($asm.GetType('Setup'))
$box=$form.Controls | Where-Object {$_ -is [Windows.Forms.TextBox]}
$box.Text=$dir
$picker=$form.Controls | Where-Object {$_ -is [Windows.Forms.ComboBox]}
if($picker.SelectedItem -ne 'Pendor Enhanced'){throw 'Module auto-selection failed'}
if(!($form.Controls | Where-Object {$_.Text -eq 'Install + shortcut'}).Enabled){throw 'Install not enabled'}
$pack=$asm.GetType('Package')
$pack.GetMethod('Install').Invoke($null,[string[]]@($dir))
$linkName=$pack.GetMethod('Shortcut').Invoke($null,[string[]]@($dir,'Pendor Enhanced',$dir))
$path=Join-Path $dir $linkName
$link=(New-Object -ComObject WScript.Shell).CreateShortcut($path)
if($link.Arguments -ne '--module "Pendor Enhanced" --no-intro' -or $link.WorkingDirectory -ne $dir -or $link.TargetPath -ne (Join-Path $dir 'mb_warband_wse2_x64_QoL_Portable.exe')){throw 'Wrong shortcut'}
$form.Dispose()
$pack.GetMethod('Remove').Invoke($null,[string[]]@($dir))
Remove-Item -LiteralPath $path,$stock,(Join-Path $module 'module.ini')
Remove-Item -LiteralPath $module
Remove-Item -LiteralPath (Join-Path $dir 'Modules')
Remove-Item -LiteralPath $dir
'PASS: module discovery, form state, launch target, module arguments, working directory'
