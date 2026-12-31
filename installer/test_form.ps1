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
if(!($form.Controls | Where-Object {$_.Text -eq 'Install'}).Enabled){throw 'Install not enabled'}
$choices=0..9 | ForEach-Object {$form.Controls["option$_"]}
if($choices.Count -ne 10 -or $choices[9].Checked -or $choices[4].Checked){throw 'Wrong defaults'}
$choices[4].Checked=$true
$choices[9].Checked=$true
$choices[6].Checked=$false
if($choices[9].Checked){throw "Max Stats needs buttons"}
if($choices[4].Checked){throw 'XP still on with hidden buttons'}
$choices[4].Checked=$true
if(!$choices[6].Checked){throw 'XP needs buttons'}
$pack=$asm.GetType('Package')
$choices[4].Checked=$false
$start=$form.Controls | Where-Object {$_.Text -eq 'Install'}
[Windows.Forms.Button].GetMethod('OnClick',[Reflection.BindingFlags]'Instance,NonPublic').Invoke($start,@([EventArgs]::Empty))
if(@(Get-ChildItem -LiteralPath $dir -Force -File).Count -ne 2){throw 'Unexpected files after install'}
$linkName=$pack.GetMethod('Shortcut').Invoke($null,[string[]]@($dir,'Pendor Enhanced',$dir))
$path=Join-Path $dir $linkName
$link=(New-Object -ComObject WScript.Shell).CreateShortcut($path)
if($link.Arguments -ne '--module "Pendor Enhanced" --no-intro' -or $link.WorkingDirectory -ne $dir -or $link.TargetPath -ne (Join-Path $dir 'mb_warband_wse2_x64_QoL_Tracker.exe')){throw 'Wrong shortcut'}
$output=$link.TargetPath
if($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 495){throw 'Wrong installed defaults'}
$pack.GetMethod('Apply').Invoke($null,@([string]$dir,[int]32))
$box.Text=''
$box.Text=$dir
if(!$choices[5].Checked -or @($choices | Where-Object {$_.Checked}).Count -ne 1){throw 'Did not remember sweep only'}
if(!$form.Controls['option5'].Enabled){throw 'Sweep should be selectable'}
if($pack.GetMethod('Shortcut').Invoke($null,[string[]]@($dir,'Pendor Enhanced',$dir)) -ne $linkName){throw 'Shortcut reuse failed'}
$info=$pack.GetMethod('LaunchInfo').Invoke($null,[string[]]@($dir,'Pendor Enhanced'))
if($info.UseShellExecute -or $info.FileName -ne $output -or $info.WorkingDirectory -ne $dir -or $info.Arguments -ne $link.Arguments){throw 'Wrong Play command'}
if($pack.GetMethod('Previous').Invoke($null,[string[]]@($output)) -ne 495){throw 'Lost previous settings'}
$undo=$form.Controls | Where-Object {$_.Text -eq 'Previous settings'}
$apply=$form.Controls | Where-Object {$_.Text -eq 'Apply changes'}
$play=$form.Controls | Where-Object {$_.Text -eq 'Play'}
if(!$undo.Enabled -or !$play.Enabled -or $apply.Enabled){throw 'Wrong installed state'}
$click=[Windows.Forms.Button].GetMethod('OnClick',[Reflection.BindingFlags]'Instance,NonPublic')
$click.Invoke($undo,@([EventArgs]::Empty))
if($play.Enabled -or !$apply.Enabled -or $choices[4].Checked){throw 'Undo should preview defaults'}
$click.Invoke($apply,@([EventArgs]::Empty))
if(!$play.Enabled -or $apply.Enabled -or $pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 495){throw 'Undo failed'}
if($pack.GetMethod('Previous').Invoke($null,[string[]]@($output)) -ne 32){throw 'Redo missing'}
if(@(Get-ChildItem -LiteralPath $dir -Force -File).Count -ne 3){throw 'Unexpected files after changes'}
$love=$form.Controls['love']
if($love.Enabled){throw 'Missing town menu accepted'}
$build=$form.Controls['oneDay']
if($build.Enabled){throw 'Missing menu accepted'}
$source=Join-Path $Game 'Modules\Pendor Enhanced\menus.txt'
$menu=Join-Path $module 'menus.txt'
if(Test-Path -LiteralPath $source){
    Copy-Item -LiteralPath $source -Destination $menu
    $detect=$pack.GetMethod('Construction',[type[]]@([string]))
    $initial=$detect.Invoke($null,[string[]]@($dir))
    if($initial -ge 0){
        $box.Text=''
        $box.Text=$dir
        if(!$build.Enabled -or $build.Checked -ne ($initial -eq 1)){throw 'Construction detection failed'}
        $original=(Get-FileHash $menu).Hash
        if(!$love.Enabled){throw 'Expected supported Pendor settlement menus'}
        $initialLove=$love.Checked
        foreach($enabled in @($true,$false,$initialLove)){
            $love.Checked=$enabled
            if($apply.Enabled){$click.Invoke($apply,@([EventArgs]::Empty))}
            $lines=[IO.File]::ReadAllLines($menu)
            foreach($id in @(122,157)){
                $kind=if($id -eq 122){4}else{3}
                $row=2+2*$id
                $choices=$lines[$row+1]
                if([int]($lines[$row].Split(' ')[-1]) -ne [regex]::Matches($choices,'mno_').Count){throw 'Menu count mismatch'}
                $target=[long]864691128455135232+$id
                $action="541 3 144115188075856143 0 $kind  CHEAT_:_Make_them_love_you  2 501 3 144115188075856143 26 99 2060 1 $target  ."
                if($choices.Contains($action) -ne $enabled){throw 'Wrong relation action'}
            }
            if($detect.Invoke($null,[string[]]@($dir)) -ne $initial){throw 'Construction changed'}
        }
        if((Get-FileHash $menu).Hash -ne $original){throw 'Relation toggle round trip differed'}
        $love.Checked=$true
        if($apply.Enabled){$click.Invoke($apply,@([EventArgs]::Empty))}
        $both=(Get-FileHash $menu).Hash
        foreach($expected in @((1-$initial),$initial)){
            $build.Checked=($expected -eq 1)
            if(!$apply.Enabled -or $play.Enabled){throw 'Cannot apply standalone module change'}
            $click.Invoke($apply,@([EventArgs]::Empty))
            if($detect.Invoke($null,[string[]]@($dir)) -ne $expected){throw 'Wrong duration'}
        }
        if((Get-FileHash $menu).Hash -ne $both){throw 'Menu round trip differed'}
        if($initial -eq 0){$build.Checked=$true; $click.Invoke($apply,@([EventArgs]::Empty))}
        $pack.GetMethod('Remove').Invoke($null,[string[]]@($dir))
        if($detect.Invoke($null,[string[]]@($dir)) -ne 0){throw 'Uninstall failed to restore timing'}
        if(Select-String -LiteralPath $menu -SimpleMatch 'mno_qol_love_'){throw 'Uninstall left the cheat active'}
        'PASS: village and town relation actions, independent toggle, restoration and removal'
        $pack.GetMethod('Install').Invoke($null,[string[]]@($dir))
        $backups=Get-ChildItem -LiteralPath $module -Filter 'menus.txt.qol-*.bak'
        if(@($backups).Count -lt 3){throw 'Missing menu backups'}
        foreach($backup in $backups){Remove-Item -LiteralPath $backup.FullName}
        'PASS: construction detection, independent toggle, byte-identical restore, backups and uninstall'
    }
    Set-Content -LiteralPath $menu -Value 'menu_center_improve unsupported'
    $box.Text=''
    $box.Text=$dir
    if($love.Enabled -or $build.Enabled){throw 'Unknown menu accepted'}
    Remove-Item -LiteralPath $menu
}
$personal=$form.Controls['personal']
if($personal.Enabled){throw 'Missing dialogue accepted'}
$inputFolder=Join-Path $Game 'Modules\Pendor Enhanced'
$conversation=Join-Path $module 'conversation.txt'
$scripts=Join-Path $module 'scripts.txt'
if(Test-Path -LiteralPath (Join-Path $inputFolder 'conversation.txt')){
    Copy-Item -LiteralPath (Join-Path $inputFolder 'conversation.txt') -Destination $conversation
    Copy-Item -LiteralPath (Join-Path $inputFolder 'scripts.txt') -Destination $scripts
    $box.Text=''
    $box.Text=$dir
    if(!$personal.Enabled){throw 'Expected compatible dialogue'}
    if($personal.Checked){$personal.Checked=$false; $click.Invoke($apply,@([EventArgs]::Empty))}
    $plain=(Get-FileHash $conversation).Hash
    $personal.Checked=$true
    $click.Invoke($apply,@([EventArgs]::Empty))
    $dialog=[IO.File]::ReadAllLines($conversation)
    $actions=@($dialog | Where-Object {$_ -like 'dlga_qol_like_*'})
    foreach($id in @(15,475,583,916,993,1151,1390)){
        if(!($actions -match "^dlga_qol_like_$($id):")){throw "Missing character action $id"}
    }
    foreach($action in $actions){
        $fields=$action.Split(' ')
        $id=[int]$fields[2]
        $reply=$id+2000
        if($action -notlike "* 1507 1 1224979098644774912 CHEAT_:_Make_them_love_you $reply 4 * 500 3 1224979098644774912 22 99 NO_VOICEOVER"){throw 'Wrong target'}
        if(!($dialog -like "dlga_qol_reply_$($id):qol_like_$id 4095 $reply 0 * $id 7 *")){throw 'Wrong return state'}
    }
    $box.Text=''
    $box.Text=$dir
    if(!$personal.Checked){throw 'Lost dialogue setting'}
    $pack.GetMethod('Remove').Invoke($null,[string[]]@($dir))
    if((Get-FileHash $conversation).Hash -ne $plain){throw 'Failed to restore dialogue'}
    $pack.GetMethod('Install').Invoke($null,[string[]]@($dir))
    # Exercise the affected 4303-entry edition, both alone and with character choices.
    if($plain -eq 'f2790fa028c1c90a9f3fa129bbe7a7d54bf55522d12502870e590ed6c9ed5be2'){
        $encoding=[Text.Encoding]::GetEncoding(28591)
        $base=[IO.File]::ReadAllText($conversation,$encoding)
        $base=$base.Replace("`r`n4308`r`n","`r`n4303`r`n").Replace('villages_up2:close_window 4095 1885','villages_up2:close_window 4095 1876')
        [IO.File]::WriteAllText($conversation,$base,$encoding)
    }
    $broken=(Get-FileHash $conversation).Hash
    $box.Text=''
    $box.Text=$dir
    $repair=$form.Controls['steward']
    if(!$repair.Enabled -or $repair.Checked){throw 'Wrong steward default'}
    $repair.Checked=$true
    $click.Invoke($apply,@([EventArgs]::Empty))
    foreach($enabled in @($false,$true)){
        $personal.Checked=$enabled
        if($apply.Enabled){$click.Invoke($apply,@([EventArgs]::Empty))}
        $lines=[IO.File]::ReadAllLines($conversation)
        if([int]$lines[1] -ne $lines.Count-2 -or !($lines -match '^dlga_villages_up2:close_window 4095 +1885 ')){throw 'Invalid steward repair'}
    }
    $box.Text=''
    $box.Text=$dir
    if(!$repair.Checked -or !$personal.Checked){throw 'Missing combined settings'}
    $repair.Checked=$false
    $click.Invoke($apply,@([EventArgs]::Empty))
    $lines=[IO.File]::ReadAllLines($conversation)
    if([int]$lines[1] -ne $lines.Count-7 -or !($lines -match '^dlga_qol_like_475:')){throw 'Lost character choices'}
    $repair.Checked=$true
    $click.Invoke($apply,@([EventArgs]::Empty))
    $pack.GetMethod('Remove').Invoke($null,[string[]]@($dir))
    if((Get-FileHash $conversation).Hash -ne $broken){throw 'Steward restore differed'}
    $pack.GetMethod('Install').Invoke($null,[string[]]@($dir))
    'PASS: steward repair, combined dialogue settings and byte-identical removal'
    Add-Content -LiteralPath $conversation -Value 'unrecognized'
    $box.Text=''
    $box.Text=$dir
    if($personal.Enabled){throw 'Unknown dialogue accepted'}
    foreach($backup in Get-ChildItem -LiteralPath $module -Filter 'conversation.txt.qol-*.bak'){Remove-Item -LiteralPath $backup.FullName}
    Remove-Item -LiteralPath $scripts,$conversation
    "PASS: $($actions.Count) character choices, hero guard, return states, uninstall and compatibility check"
}
# Test Personal Hunting Rifle optional cheat toggle, asset deployment, and save-compatible uninstall
$rifle=$form.Controls['rifle']
if($rifle.Enabled){throw 'Missing Pendor files accepted for rifle'}
$pendorFiles=@('module.ini','item_kinds1.txt','menus.txt','sounds.txt','particle_systems.txt')
if($pendorFiles | ForEach-Object {Test-Path -LiteralPath (Join-Path $inputFolder $_)} | Where-Object {!$_} | Measure-Object | ForEach-Object {$_.Count -eq 0}){
    foreach($f in $pendorFiles){Copy-Item -LiteralPath (Join-Path $inputFolder $f) -Destination (Join-Path $module $f) -Force}
    $origItemCount=[int](Get-Content (Join-Path $module 'item_kinds1.txt') -TotalCount 2)[1]
    $box.Text=''
    $box.Text=$dir
    if(!$rifle.Enabled){throw 'Rifle should be enabled when Pendor files exist'}
    if($rifle.Checked){
        $rifle.Checked=$false
        $click.Invoke($apply,@([EventArgs]::Empty))
        $origItemCount=[int](Get-Content (Join-Path $module 'item_kinds1.txt') -TotalCount 2)[1] - 2
    }
    $rifle.Checked=$true
    $click.Invoke($apply,@([EventArgs]::Empty))
    if(($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -band 1024) -eq 0){throw 'Engine bit 10 not set for rifle'}
    if(!(Test-Path (Join-Path $module 'Resource\warband_qol_rifle.brf'))){throw 'Missing rifle BRF'}
    if(!(Test-Path (Join-Path $module 'Textures\qol_hunting_rifle_diff.dds'))){throw 'Missing rifle DDS'}
    if(!(Test-Path (Join-Path $module 'Sounds\qol_rifle_shot.wav'))){throw 'Missing rifle WAV'}
    $newItemCount=[int](Get-Content (Join-Path $module 'item_kinds1.txt') -TotalCount 2)[1]
    if($newItemCount -ne ($origItemCount + 2)){throw 'Rifle item_kinds1 count mismatch'}
    if(!(Select-String -LiteralPath (Join-Path $module 'menus.txt') -SimpleMatch 'mno_qol_rifle_claim')){throw 'Missing camp acquire option'}
    if(!(Select-String -LiteralPath (Join-Path $module 'menus.txt') -SimpleMatch 'mno_qol_rifle_remove')){throw 'Missing camp safe-remove option'}
    # Save-compatible uninstall (default) preserves item count with inert invalid_item stubs
    $rifle.Checked=$false
    $click.Invoke($apply,@([EventArgs]::Empty))
    if(($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -band 1024) -ne 0){throw 'Engine bit 10 still set after disable'}
    $stubItemCount=[int](Get-Content (Join-Path $module 'item_kinds1.txt') -TotalCount 2)[1]
    if($stubItemCount -ne ($origItemCount + 2)){throw 'Save-compatible uninstall shifted item count'}
    if(!(Select-String -LiteralPath (Join-Path $module 'item_kinds1.txt') -SimpleMatch 'Personal_Hunting_Rifle_(Disabled)')){throw 'Missing inert rifle stub'}
    if(Test-Path (Join-Path $module 'Resource\warband_qol_rifle.brf')){throw 'Rifle BRF not cleaned up'}
    if(Select-String -LiteralPath (Join-Path $module 'menus.txt') -SimpleMatch 'mno_qol_rifle_claim'){throw 'Camp acquire option left active'}
    foreach($bak in Get-ChildItem -LiteralPath $module -Filter '*.qol-*.bak'){Remove-Item -LiteralPath $bak.FullName}
    foreach($sub in @('Resource','Textures','Sounds')){if(Test-Path (Join-Path $module $sub)){Remove-Item -LiteralPath (Join-Path $module $sub) -Recurse -Force}}
    foreach($f in $pendorFiles){if($f -ne 'module.ini'){Remove-Item -LiteralPath (Join-Path $module $f) -Force}}
    Set-Content -LiteralPath (Join-Path $module 'module.ini') -Value ''
    'PASS: Personal Hunting Rifle toggle, assets, save-safe items, camp menu, and save-compatible stub uninstall'
}
$form.Dispose()
$pack.GetMethod('Remove').Invoke($null,[string[]]@($dir))
Remove-Item -LiteralPath $path,$stock,(Join-Path $module 'module.ini')
Remove-Item -LiteralPath $module
Remove-Item -LiteralPath (Join-Path $dir 'Modules')
Remove-Item -LiteralPath $dir
'PASS: selection, reconfiguration, undo, Play command, single-file footprint, shortcut reuse, module discovery, form state, launch target, module arguments, working directory'
