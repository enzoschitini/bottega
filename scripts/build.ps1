# Builds dist\Bottega\ and dist\Bottega.zip. Everything is written inside the project folder:
# no installer, shortcuts or registry.
#   powershell -File scripts\build.ps1
# If the execution policy refuses it, run the three commands below by hand; do not change the policy.
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$env:UV_CACHE_DIR = Join-Path $root '.cache\uv'
$env:UV_PYTHON_DOWNLOADS = 'never'
$env:PYINSTALLER_CONFIG_DIR = Join-Path $root '.cache\pyinstaller'
$dist = Join-Path $root 'dist'
$app = Join-Path $dist 'Bottega'
$zip = Join-Path $dist 'Bottega.zip'

# The data of a portable copy lives in dist\Bottega\data: a rebuild must not delete it.
$data = Join-Path $app 'data'
if (Test-Path $data) {
    throw "$data holds saved data and would be erased. Move it elsewhere and build again."
}

Push-Location $root
try {
    uv run pyinstaller bottega.spec --noconfirm --distpath $dist --workpath (Join-Path $root '.cache\pyinstaller\build')
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with code $LASTEXITCODE" }
    Compress-Archive -Path $app -DestinationPath $zip -Force
} finally {
    Pop-Location
}
'{0}  {1:N1} MB' -f $zip, ((Get-Item $zip).Length / 1MB)
