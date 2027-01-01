# Run from the source checkout after testing dist. Never put signing keys here.
[CmdletBinding(SupportsShouldProcess)]
param(
    [ValidatePattern('^[0-9A-Fa-f]{40}$')][string]$Thumbprint,
    [string]$SignTool,
    [switch]$MachineStore
)
if (!$Thumbprint) {
    $available = @(Get-ChildItem Cert:\CurrentUser\My,Cert:\LocalMachine\My -CodeSigningCert |
        Where-Object { $_.HasPrivateKey -and $_.NotAfter -gt (Get-Date) })
    if (!$available.Count) {
        Write-Warning 'No unexpired code-signing certificate with a private key was found. Connect your signing token or set up your certificate provider first. See docs\signing.md. Nothing was signed.'
    } else {
        $available | Select-Object Subject,Thumbprint,NotAfter,PSParentPath | Format-List
        Write-Warning 'Choose your publisher certificate above and run the script with -Thumbprint followed by its 40-character ID. Add -MachineStore for LocalMachine. Nothing was signed.'
    }
    return
}
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$source=Join-Path $root 'dist\WarbandQol.exe'
$expected=((Get-Content (Join-Path $root 'dist\SHA256SUMS') -Raw).Trim() -split '\s+')[0]
$stream=[IO.File]::OpenRead($source)
try { $actual=(Get-FileHash -InputStream $stream -Algorithm SHA256).Hash } finally { $stream.Dispose() }
if($actual -ne $expected){throw 'Installer differs from the tested build.'}
$version=(Get-Item -LiteralPath $source).VersionInfo.FileVersion
if($version -notmatch '^\d+\.\d+\.\d+\.0$'){throw 'Missing release version.'}
$version=$version.Substring(0,$version.Length-2)
$folder=Join-Path $root "release\v$version"
$exe=Join-Path $folder 'WarbandQol.exe'
$sums=Join-Path $folder 'SHA256SUMS'
if((Test-Path -LiteralPath $exe) -or (Test-Path -LiteralPath $sums)){throw "Archive the previous files in $folder first."}
if(!$PSCmdlet.ShouldProcess($exe,"Sign the verified copy of $source and generate SHA256SUMS")){return}
$store=if($MachineStore){'LocalMachine'}else{'CurrentUser'}
$cert=Get-Item -LiteralPath "Cert:\$store\My\$Thumbprint"
if(!$cert.HasPrivateKey -or $cert.NotAfter -le (Get-Date)){throw 'An unexpired signing certificate with a private key is required.'}
if(!$SignTool){
    $SignTool=Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" -ErrorAction SilentlyContinue |
        Sort-Object {[version]$_.Directory.Parent.Name} -Descending | Select-Object -First 1 -ExpandProperty FullName
}
if(!$SignTool -or !(Test-Path -LiteralPath $SignTool -PathType Leaf)){throw 'Install Windows SDK Signing Tools or provide -SignTool with its full path.'}
New-Item -ItemType Directory -Force -Path $folder | Out-Null
Copy-Item -LiteralPath $source -Destination $exe
$storeArgs=@()
if($MachineStore){$storeArgs+= '/sm'}
& $SignTool sign @storeArgs /sha1 $Thumbprint /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 /d 'Warband QoL' $exe
if($LASTEXITCODE -ne 0){throw 'Signing or timestamping failed. Do not publish this copy.'}
& $SignTool verify /pa /all /v /tw $exe
if($LASTEXITCODE -ne 0){throw 'Signature verification failed. Do not publish this copy.'}
$sig=Get-AuthenticodeSignature -LiteralPath $exe
if($sig.Status -ne 'Valid' -or !$sig.TimeStamperCertificate -or $sig.SignerCertificate.Thumbprint -ne $Thumbprint){
    throw 'Publisher or timestamp check failed. Do not publish this copy.'
}
$hash=(Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -LiteralPath $sums -Value "$hash  WarbandQol.exe" -Encoding ASCII
"Verified release files in $folder"
