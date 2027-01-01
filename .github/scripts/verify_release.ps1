$ErrorActionPreference = 'Stop'
$version = $env:GITHUB_REF_NAME.TrimStart('v')
$dist = Join-Path $env:GITHUB_WORKSPACE 'pyappify_dist'
$launcher = Get-Item -LiteralPath $env:SIGNED_LAUNCHER
$hash = (Get-FileHash -LiteralPath $launcher.FullName).Hash
if ((Get-AuthenticodeSignature -LiteralPath $launcher.FullName).Status -ne 'Valid') {
    throw 'The launcher signature was invalidated during packaging'
}
function Assert-LauncherHash([string]$archive, [string[]]$entries) {
    $target = Join-Path $env:RUNNER_TEMP ([Guid]::NewGuid().ToString())
    & 7z x -y "-o$target" $archive @entries | Out-Null
    if ($LASTEXITCODE) { throw "Extraction failed for $archive" }
    foreach ($entry in $entries) {
        $file = Join-Path $target $entry
        if ((Get-FileHash -LiteralPath $file).Hash -ne $hash) {
            throw "Signed launcher mismatch in $archive ($entry)"
        }
    }
    Write-Host "Verified launcher in $archive"
}

$setups = @("ok-ww-win32-online-setup-$version.exe")
foreach ($profile in 'China','Global') {
    $base = "ok-ww-win32-$profile"
    $setups += "$base-setup-$version.exe", "$base-setup-$version-http-update.exe"
    $index = Get-Content -LiteralPath (Join-Path $dist "$base-update.json") -Raw | ConvertFrom-Json
    $zip = Join-Path $dist "$base-full-$env:GITHUB_REF_NAME.zip"
    if ($index.version -ne $env:GITHUB_REF_NAME -or $index.full.file -ne (Split-Path $zip -Leaf) -or
        $index.full.sha256 -ne (Get-FileHash -LiteralPath $zip).Hash) {
        throw "Invalid $profile package index"
    }
    Assert-LauncherHash $zip @('ok-ww\ok-ww.exe', 'ok-ww\data\apps\ok-ww\pyappify-launcher.exe')
}
foreach ($name in $setups) {
    $setup = Join-Path $dist $name
    if ((Get-AuthenticodeSignature -LiteralPath $setup).Status -ne 'Valid') {
        throw "Invalid signature on $name"
    }
    Assert-LauncherHash $setup @('ok-ww.exe')
}
if (@(Get-ChildItem -LiteralPath $dist -File).Count -ne 9) { throw 'Expected nine release assets' }
