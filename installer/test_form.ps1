param([Parameter(Mandatory=$true)][string]$Game)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
$exe=Join-Path $PSScriptRoot '..\dist\WarbandQol.exe'
$asm=[Reflection.Assembly]::LoadFile((Resolve-Path $exe).Path)
$dir=Join-Path ([IO.Path]::GetTempPath()) ('Warband QoL '+[guid]::NewGuid().ToString())
$module=Join-Path $dir 'Modules\Pendor Enhanced'
New-Item -ItemType Directory -Path $module | Out-Null
$stock=Join-Path $dir 'mb_warband_wse2_x64.exe'
Copy-Item -LiteralPath (Join-Path $Game 'mb_warband_wse2_x64.exe') -Destination $stock
New-Item -ItemType File -Path (Join-Path $module 'module.ini') | Out-Null
# Model the action table used by the kick handler.
$anim=@{20='prepare_kick_0';21='prepare_kick_1';22='prepare_kick_2';23='prepare_kick_3';24='kick_right_leg';25='kick_left_leg';394='strike_abdomen_front';425='strike3_abdomen_front';440='strike_fall_back_rise';441='strike_fall_back_rise_upper'}
$actionFile=Join-Path $module 'actions.txt'
@('442'; foreach($i in 0..441){if($anim.ContainsKey($i)){" $($anim[$i]) 0 0 1";' 0.1 test 0 1'}else{' unused 0 0 0'}}) | Set-Content -Encoding ASCII $actionFile
$form=[Activator]::CreateInstance($asm.GetType('Setup'))
$box=$form.Controls | Where-Object {$_ -is [Windows.Forms.TextBox]}
$packageType=$asm.GetType('Package')
$library=Join-Path $dir 'Second library'
$apps=Join-Path $library 'steamapps'
$candidate=Join-Path $apps 'common\Warband custom'
$index=Join-Path $dir 'steamapps'
New-Item -ItemType Directory -Path $candidate,$index | Out-Null
(' "path"  "'+$library.Replace('\','\\')+'"') | Set-Content -Encoding ASCII (Join-Path $index 'libraryfolders.vdf')
'"installdir" "Warband custom"' | Set-Content -Encoding ASCII (Join-Path $apps 'appmanifest_48700.acf')
$found=$packageType.GetMethod('SteamPaths').Invoke($null,[string[]]@($dir))
if($found -notcontains $candidate){throw 'Missed Steam library or custom manifest'}
$box.Text=$candidate
$badge=$form.Controls['compatibility']
if($badge.Text -notlike '*missing*'){throw 'Missing WSE2 not reported'}
$bad=Join-Path $candidate 'mb_warband_wse2_x64.exe'
Copy-Item $stock $bad
$stream=[IO.File]::OpenWrite($bad)
try{$stream.WriteByte(0)}finally{$stream.Dispose()}
$box.Text=''
$box.Text=$candidate
if($badge.Text -notlike 'Check*' -or ($form.Controls | Where-Object {$_.Text -eq 'Install'}).Enabled){throw 'Accepted modified WSE2'}
$best=$packageType.GetMethod('BestFolder').Invoke($null,(,[string[]]@($candidate,$dir)))
if($best -ne $dir){throw 'Failed to prefer compatible WSE2'}
Remove-Item -LiteralPath $bad,(Join-Path $index 'libraryfolders.vdf'),(Join-Path $apps 'appmanifest_48700.acf')
Remove-Item -LiteralPath $candidate,(Join-Path $apps 'common'),$apps,$library,$index
$box.Text=$dir
if($badge.Text -notlike '*verified*'){throw 'Supported WSE2 not detected'}
'PASS: Steam library, custom game path, missing and modified WSE2, compatible folder priority'
$picker=$form.Controls | Where-Object {$_ -is [Windows.Forms.ComboBox]}
if($picker.SelectedItem -ne 'Pendor Enhanced'){throw 'Module auto-selection failed'}
if(!($form.Controls | Where-Object {$_.Text -eq 'Install'}).Enabled){throw 'Install not enabled'}
$choices=0..23 | ForEach-Object {$form.Controls["option$_"]}
if($choices.Count -ne 24 -or !$choices[23].Checked -or $choices[22].Checked -or $choices[21].Checked -or $choices[20].Checked -or $choices[19].Checked -or $choices[18].Checked -or $choices[17].Checked -or $choices[13].Checked -or $choices[12].Checked -or $choices[11].Checked -or $choices[10].Checked -or $choices[9].Checked -or $choices[4].Checked){throw 'Wrong defaults'}
if(!$choices[16].Checked){throw 'Missing exchange in defaults'}
$form.ShowInTaskbar=$false
$form.StartPosition='Manual'
$form.Location=[Drawing.Point]::new(-5000,-5000)
$form.Show()
$help=$form.Controls | Where-Object {$_.Name -like '*Help'}
if($help.Count -ne 36 -or ($help | Where-Object {!$_.AccessibleDescription})){throw 'Missing option help'}
if(!$choices[23].Visible -or !$choices[16].Visible -or !$choices[18].Visible -or !$choices[22].Visible -or $choices[11].Visible -or $choices[17].Visible -or $choices[19].Visible -or $choices[20].Visible -or $choices[21].Visible){throw 'Wrong QoL page'}
$form.Controls['cheatsTab'].PerformClick()
if($choices[23].Visible -or $choices[16].Visible -or $choices[18].Visible -or $choices[22].Visible -or !$choices[11].Visible -or !$choices[12].Visible -or !$choices[17].Visible -or !$choices[19].Visible -or !$choices[20].Visible -or !$choices[21].Visible){throw 'Wrong Cheats page'}
$form.Controls['qolTab'].PerformClick()
$form.Hide()
$choices[4].Checked=$true
$choices[9].Checked=$true
$choices[6].Checked=$false
if($choices[9].Checked -or $choices[16].Checked -or $choices[23].Checked){throw 'Max Stats, transfers and Sort need buttons'}
$choices[23].Checked=$true
if(!$choices[6].Checked){throw 'Sort did not enable buttons'}
$choices[6].Checked=$false
if(!$choices[4].Checked){throw 'F7 combination requires no buttons'}
$choices[1].Checked=$false
if($choices[4].Checked){throw 'XP has neither a button nor F7'}
$choices[1].Checked=$true
$choices[7].Checked=$false
$choices[4].Checked=$true
if(!$choices[6].Checked){throw 'XP needs buttons without F7'}
$choices[7].Checked=$true
$choices[23].Checked=$true
$choices[16].Checked=$true
$pack=$asm.GetType('Package')
$choices[4].Checked=$false
$start=$form.Controls | Where-Object {$_.Text -eq 'Install'}
[Windows.Forms.Button].GetMethod('OnClick',[Reflection.BindingFlags]'Instance,NonPublic').Invoke($start,@([EventArgs]::Empty))
if(@(Get-ChildItem -LiteralPath $dir -Force -File).Count -ne 2){throw 'Unexpected files after install'}
$linkName=$pack.GetMethod('Shortcut').Invoke($null,[string[]]@($dir,'Pendor Enhanced',$dir))
$path=Join-Path $dir $linkName
$link=(New-Object -ComObject WScript.Shell).CreateShortcut($path)
if($link.Arguments -ne '--no-intro --module Pendor Enhanced' -or $link.WorkingDirectory -ne $dir -or $link.TargetPath -ne (Join-Path $dir 'mb_warband_wse2_x64_QoL_Tracker.exe')){throw 'Wrong shortcut'}
$output=$link.TargetPath
if($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 8454639){throw 'Wrong installed defaults'}
$pack.GetMethod('Apply').Invoke($null,@([string]$dir,[int]32))
$box.Text=''
$box.Text=$dir
if(!$choices[5].Checked -or @($choices | Where-Object {$_.Checked}).Count -ne 1){throw 'Did not remember sweep only'}
if(!$form.Controls['option5'].Enabled){throw 'Sweep should be selectable'}
$link.Arguments='--module "Pendor Enhanced" --no-intro'
$link.Save()
if($pack.GetMethod('Shortcut').Invoke($null,[string[]]@($dir,'Pendor Enhanced',$dir)) -ne $linkName){throw 'Shortcut reuse failed'}
$link=(New-Object -ComObject WScript.Shell).CreateShortcut($path)
if($link.Arguments -ne '--no-intro --module Pendor Enhanced'){throw 'Legacy shortcut not updated'}
$info=$pack.GetMethod('LaunchInfo').Invoke($null,[string[]]@($dir,'Pendor Enhanced'))
if($info.UseShellExecute -or $info.FileName -ne $output -or $info.WorkingDirectory -ne $dir -or $info.Arguments -ne $link.Arguments){throw 'Wrong Play command'}
if($pack.GetMethod('Previous').Invoke($null,[string[]]@($output)) -ne 8454639){throw 'Lost previous settings'}
$undo=$form.Controls | Where-Object {$_.Text -eq 'Previous settings'}
$apply=$form.Controls | Where-Object {$_.Text -eq 'Apply changes'}
$play=$form.Controls | Where-Object {$_.Text -eq 'Play'}
if(!$undo.Enabled -or !$play.Enabled -or $apply.Enabled){throw 'Wrong installed state'}
$click=[Windows.Forms.Button].GetMethod('OnClick',[Reflection.BindingFlags]'Instance,NonPublic')
$click.Invoke($undo,@([EventArgs]::Empty))
if($play.Enabled -or !$apply.Enabled -or $choices[4].Checked){throw 'Undo should preview defaults'}
$click.Invoke($apply,@([EventArgs]::Empty))
if(!$play.Enabled -or $apply.Enabled -or $pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 8454639){throw 'Undo failed'}
if($pack.GetMethod('Previous').Invoke($null,[string[]]@($output)) -ne 32){throw 'Redo missing'}
if(@(Get-ChildItem -LiteralPath $dir -Force -File).Count -ne 3){throw 'Unexpected files after changes'}
$click.Invoke(($form.Controls | Where-Object {$_.Text -eq 'Select all'}),@([EventArgs]::Empty))
if(@($choices | Where-Object {$_.Checked}).Count -ne 24){throw 'Select all failed'}
$choices[9].Checked=$false # Max Stats also requires the Pendor camp menu
$choices[11].Checked=$false # this minimal fixture has no Pendor asset files
$choices[13].Checked=$false
$choices[14].Checked=$false
$choices[15].Checked=$false
$choices[18].Checked=$false
$choices[20].Checked=$false
$click.Invoke($apply,@([EventArgs]::Empty))
foreach($choice in $choices){$choice.Checked=$false}
$choices[10].Checked=$true
$click.Invoke($apply,@([EventArgs]::Empty))
if($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 1024){throw 'Multi Hit alone failed'}
$click.Invoke($undo,@([EventArgs]::Empty))
if(!$choices[10].Checked -or !$choices[6].Checked){throw 'Multi Hit history failed'}
$click.Invoke(($form.Controls | Where-Object {$_.Text -eq 'Defaults'}),@([EventArgs]::Empty))
if($choices[10].Checked -or $choices[11].Checked -or $choices[12].Checked -or $choices[13].Checked -or $choices[17].Checked -or $choices[18].Checked){throw 'Optional cheat/fief in Defaults'}
$click.Invoke($apply,@([EventArgs]::Empty))
if($pack.GetMethod('Previous').Invoke($null,[string[]]@($output)) -ne 1024){throw 'Lost bit 10'}
foreach($choice in $choices){$choice.Checked=$false}
$choices[17].Checked=$true
$click.Invoke($apply,@([EventArgs]::Empty))
if($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 131072){throw 'Always capture lords alone failed'}
$click.Invoke(($form.Controls | Where-Object {$_.Text -eq 'Defaults'}),@([EventArgs]::Empty))
$click.Invoke($apply,@([EventArgs]::Empty))
if($pack.GetMethod('Previous').Invoke($null,[string[]]@($output)) -ne 131072){throw 'Lost bit 17 history'}
'PASS: Multi Hit alone, Always capture lords alone, Select all (24 options), history and Defaults'

foreach($choice in $choices){$choice.Checked=$false}
$choices[22].Checked=$true
$click.Invoke($apply,@([EventArgs]::Empty))
if($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 4194304){throw 'Sprint alone failed'}
$click.Invoke(($form.Controls | Where-Object {$_.Text -eq 'Defaults'}),@([EventArgs]::Empty))
if($choices[22].Checked){throw 'Sprint should be opt-in'}
$click.Invoke($apply,@([EventArgs]::Empty))
if($pack.GetMethod('Previous').Invoke($null,[string[]]@($output)) -ne 4194304){throw 'Lost bit 22 history'}

foreach($choice in $choices){$choice.Checked=$false}
$choices[21].Checked=$true
$click.Invoke($apply,@([EventArgs]::Empty))
if($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 2097152){throw 'Favored auto-battle alone failed'}
$click.Invoke(($form.Controls | Where-Object {$_.Text -eq 'Defaults'}),@([EventArgs]::Empty))
if($choices[21].Checked){throw 'Favored auto-battle should be opt-in'}
$click.Invoke($apply,@([EventArgs]::Empty))
if($pack.GetMethod('Previous').Invoke($null,[string[]]@($output)) -ne 2097152){throw 'Lost bit 21 history'}

foreach($choice in $choices){$choice.Checked=$false}
$choices[19].Checked=$true
$click.Invoke($apply,@([EventArgs]::Empty))
if($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 524288){throw 'No horse knockdowns alone failed'}
$click.Invoke(($form.Controls | Where-Object {$_.Text -eq 'Defaults'}),@([EventArgs]::Empty))
if($choices[19].Checked){throw 'Horse protection should be opt-in'}
$click.Invoke($apply,@([EventArgs]::Empty))
if($pack.GetMethod('Previous').Invoke($null,[string[]]@($output)) -ne 524288){throw 'Lost bit 19 history'}

# Verify Fief Manager (Bit 18 = 262144) standalone, presentations.txt round-trip & byte-identical restore
$prsntSrc=Join-Path $Game 'Modules\Pendor Enhanced\presentations.txt'
$prsntDst=Join-Path $module 'presentations.txt'
if(Test-Path -LiteralPath $prsntSrc){
    Copy-Item -LiteralPath $prsntSrc -Destination $prsntDst
    $dependencies = 'menus.txt','scripts.txt','simple_triggers.txt','conversation.txt'
    foreach($name in $dependencies){
        Copy-Item -LiteralPath (Join-Path (Split-Path $prsntSrc) $name) -Destination $module
    }
    $origPrsntHash=(Get-FileHash $prsntDst).Hash
    $configure = $pack.GetMethod('ConfigureModule')
    foreach($name in $dependencies){
        $depPath = Join-Path $module $name
        $data = [IO.File]::ReadAllBytes($depPath)
        [IO.File]::WriteAllText($depPath,'unsupported')
        $rejected = $false
        try { $configure.Invoke($null,@([string]$dir,'Pendor Enhanced',262144,0,0)) }
        catch { $rejected = $_.Exception.GetBaseException() -is [IO.IOException] }
        [IO.File]::WriteAllBytes($depPath,$data)
        if(!$rejected -or (Get-FileHash $prsntDst).Hash -ne $origPrsntHash){throw "Accepted incompatible $name"}
    }
    foreach($choice in $choices){$choice.Checked=$false}
    $choices[18].Checked=$true
    $click.Invoke($apply,@([EventArgs]::Empty))
    if($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 262144){throw 'Fief Manager alone failed'}
    $managed = [IO.File]::ReadAllBytes($prsntDst)
    [IO.File]::AppendAllText($prsntDst,'external edit')
    $editedHash = (Get-FileHash $prsntDst).Hash
    foreach($mask in 262144,8454639){
        $rejected = $false
        try { $configure.Invoke($null,@([string]$dir,'Pendor Enhanced',$mask,0,0)) }
        catch { $rejected = $_.Exception.GetBaseException() -is [IO.IOException] }
        if(!$rejected -or (Get-FileHash $prsntDst).Hash -ne $editedHash){throw 'External presentation edit lost'}
    }
    [IO.File]::WriteAllBytes($prsntDst,$managed)
    if(!(Select-String -LiteralPath $prsntDst -SimpleMatch 'prsnt_qol_fief_manager')){throw 'Missing prsnt_qol_fief_manager in presentations.txt'}
    $click.Invoke(($form.Controls | Where-Object {$_.Text -eq 'Defaults'}),@([EventArgs]::Empty))
    $click.Invoke($apply,@([EventArgs]::Empty))
    if((Get-FileHash $prsntDst).Hash -ne $origPrsntHash){throw 'Disabling Fief Manager failed to restore presentations.txt'}
    foreach($backup in Get-ChildItem -LiteralPath $module -Filter 'presentations.txt.qol-*.bak'){Remove-Item -LiteralPath $backup.FullName}
    foreach($name in $dependencies){Remove-Item -LiteralPath (Join-Path $module $name)}
    Remove-Item -LiteralPath $prsntDst
    'PASS: Fief Manager standalone (Bit 18) and byte-identical presentations.txt round-trip'
}

# Verify Spartan Kick standalone (4096), combined with Multi Hit (5120), sounds.txt round-trip & restore
$soundsSrc=Join-Path $Game 'Modules\Pendor Enhanced\sounds.txt'
$soundsDst=Join-Path $module 'sounds.txt'
if(Test-Path -LiteralPath $soundsSrc){
    Copy-Item -LiteralPath $soundsSrc -Destination $soundsDst
    $origSoundsHash=(Get-FileHash $soundsDst).Hash
    foreach($choice in $choices){$choice.Checked=$false}
    $choices[12].Checked=$true
    $click.Invoke($apply,@([EventArgs]::Empty))
    if($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 4096){throw 'Spartan Kick alone failed'}
    if(!(Test-Path -LiteralPath (Join-Path $module 'Sounds\qol_spartan_kick.wav'))){throw 'Missing deployed kick wav'}
    if(!(Select-String -LiteralPath $soundsDst -SimpleMatch 'snd_qol_spartan_kick')){throw 'Missing snd_qol_spartan_kick in sounds.txt'}
    $choices[10].Checked=$true
    $click.Invoke($apply,@([EventArgs]::Empty))
    if($pack.GetMethod('Installed').Invoke($null,[string[]]@($output)) -ne 5120){throw 'Spartan Kick + Multi Hit failed'}
    $click.Invoke(($form.Controls | Where-Object {$_.Text -eq 'Defaults'}),@([EventArgs]::Empty))
    $click.Invoke($apply,@([EventArgs]::Empty))
    if($pack.GetMethod('Previous').Invoke($null,[string[]]@($output)) -ne 5120){throw 'Lost bit 12 history'}
    if((Get-FileHash $soundsDst).Hash -ne $origSoundsHash){throw 'Disabling Spartan Kick failed to restore sounds.txt'}
    if(Test-Path -LiteralPath (Join-Path $module 'Sounds\qol_spartan_kick.wav')){throw 'Kick wav not removed on disable'}
    foreach($backup in Get-ChildItem -LiteralPath $module -Filter 'sounds.txt.qol-*.bak'){Remove-Item -LiteralPath $backup.FullName}
    Remove-Item -LiteralPath $soundsDst
    if(Test-Path -LiteralPath (Join-Path $module 'Sounds')){Remove-Item -LiteralPath (Join-Path $module 'Sounds')}
    'PASS: Spartan Kick alone, combined with Multi Hit, history, and byte-identical sounds.txt round-trip'
}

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
                $choicesText=$lines[$row+1]
                if([int]($lines[$row].Split(' ')[-1]) -ne [regex]::Matches($choicesText,'mno_').Count){throw 'Menu count mismatch'}
                $target=[long]864691128455135232+$id
                $action="541 3 144115188075856143 0 $kind  CHEAT_:_Make_them_love_you  2 501 3 144115188075856143 26 99 2060 1 $target  ."
                if($choicesText.Contains($action) -ne $enabled){throw 'Wrong relation action'}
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
    $recruit=$form.Controls['recruitTemplars']
    if(!$recruit.Enabled -or $recruit.Checked){throw 'Wrong recruitTemplars default'}
    $recruit.Checked=$true
    $click.Invoke($apply,@([EventArgs]::Empty))
    $lines=[IO.File]::ReadAllLines($conversation)
    if(!($lines -like 'dlga_steward_menu:qol_recruit_templars 69631 993 * Recruit_Templars 998 2 1610 3 648518346341351424 360287970189640027 25 1610 3 648518346341351424 360287970189640084 25 NO_VOICEOVER')){throw 'Missing Steward Recruit Templars dialogue'}
    $box.Text=''
    $box.Text=$dir
    if(!$recruit.Checked -or !$repair.Checked -or !$personal.Checked){throw 'Lost combined dialogue settings with recruitTemplars'}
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
$before=(Get-FileHash $output).Hash
$native=Join-Path $dir 'Modules\Native'
New-Item -ItemType Directory -Path $native | Out-Null
Copy-Item $actionFile $native
Copy-Item (Join-Path $module 'module.ini') $native
$box.Text=''
$box.Text=$dir
$picker.SelectedItem='Native'
$click.Invoke(($form.Controls | Where-Object {$_.Text -eq 'Select all'}),@([EventArgs]::Empty))
foreach($i in 8,11,13,14,15,18,20,21){
    if($choices[$i].Enabled -or $choices[$i].Checked -or $form.Controls["option$($i)Help"].AccessibleDescription -notlike 'Requires Pendor Enhanced*'){throw "Leaked option $i"}
}
if(!$choices[19].Checked -or !$choices[12].Enabled -or !$choices[16].Checked -or !$choices[17].Enabled -or !$choices[17].Checked){throw 'Missing supported actions'}
$click.Invoke($apply,@([EventArgs]::Empty))
$nativeInfo=$pack.GetMethod('LaunchInfo').Invoke($null,[string[]]@($dir,'Native'))
$nativeExe=$nativeInfo.FileName
if($nativeExe -eq $output -or $nativeInfo.Arguments -ne '--no-intro --module Native' -or $pack.GetMethod('Installed').Invoke($null,[string[]]@($nativeExe)) -ne (202495 -bor 524288 -bor 4194304 -bor 8388608)){throw 'Wrong Native launch'}
$nativeLink=Join-Path $dir ($pack.GetMethod('Shortcut').Invoke($null,[string[]]@($dir,'Native',$dir)))
if((New-Object -ComObject WScript.Shell).CreateShortcut($nativeLink).TargetPath -ne $nativeExe){throw 'Wrong Native shortcut'}
Remove-Item -LiteralPath $nativeLink
$click.Invoke(($form.Controls | Where-Object {$_.Text -eq 'Defaults'}),@([EventArgs]::Empty))
$click.Invoke($apply,@([EventArgs]::Empty))
$click.Invoke($undo,@([EventArgs]::Empty))
if(!$choices[12].Checked -or $choices[11].Checked){throw 'Wrong Native history'}
$picker.SelectedItem='Pendor Enhanced'
if(!$choices[11].Enabled -or !$play.Enabled){throw 'Pendor selection lost'}
Remove-Item -LiteralPath (Join-Path $native 'actions.txt')
$picker.SelectedItem='Native'
if($choices[12].Enabled -or !$play.Enabled){throw 'Incompatible actions accepted'}
$pack.GetMethod('RemoveModule').Invoke($null,[string[]]@($dir,'Native'))
if((Test-Path $nativeExe) -or (Get-FileHash $output).Hash -ne $before){throw 'Unsafe Native removal'}
Remove-Item -LiteralPath (Join-Path $native 'module.ini')
Remove-Item -LiteralPath $native,$actionFile
'PASS: module isolation, presets, history, help, kick checks, shortcuts, launch and removal'
$form.Dispose()
$pack.GetMethod('Remove').Invoke($null,[string[]]@($dir))
Remove-Item -LiteralPath $path,$stock,(Join-Path $module 'module.ini')
Remove-Item -LiteralPath $module
Remove-Item -LiteralPath (Join-Path $dir 'Modules')
Remove-Item -LiteralPath $dir
'PASS: selection, reconfiguration, undo, Play command, single-file footprint, shortcut reuse, module discovery, form state, launch target, module arguments, working directory'
