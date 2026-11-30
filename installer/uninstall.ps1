param([switch]$Yes)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$manifest = Join-Path $root 'installed-files.txt'
try {
    if (-not $Yes) {
        Write-Host 'Dong DLS Editor truoc khi go. Ban sao luu va du lieu cua ban se duoc giu lai.'
        if ((Read-Host 'Go DLS Editor? Nhap YES de tiep tuc') -cne 'YES') { return }
    }
    $paths = @(Get-Content -LiteralPath $manifest | Where-Object { $_ })
    $dirs = @{}
    $protected = @('Go_cai_dat.bat', 'uninstall.ps1', 'installed-files.txt')
    foreach ($relative in $paths) {
        $parts = $relative -split '[/\\]'
        if ([IO.Path]::IsPathRooted($relative) -or ($parts | Where-Object { $_ -eq '..' -or $_ -eq '.' -or $_ -eq '' }) -or $parts[0] -in @('backups', 'data')) {
            throw "Duong dan khong hop le trong danh sach: $relative"
        }
        $path = $root
        foreach ($part in $parts) {
            $path = Join-Path $path $part
            if (Test-Path -LiteralPath $path) {
                $item = Get-Item -LiteralPath $path -Force
                if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Khong the xu ly lien ket: $path" }
            }
        }
    }
    foreach ($relative in $paths) {
        if ($relative -in $protected) { continue }
        $path = Join-Path $root $relative
        if (Test-Path -LiteralPath $path -PathType Leaf) { Remove-Item -LiteralPath $path -Force }
        $parent = Split-Path -Parent $path
        while ($parent -ne $root -and $parent.Length -gt $root.Length) {
            $dirs[$parent] = $true
            $parent = Split-Path -Parent $parent
        }
    }
    foreach ($dir in ($dirs.Keys | Sort-Object Length -Descending)) {
        if ((Test-Path -LiteralPath $dir -PathType Container) -and @(Get-ChildItem -LiteralPath $dir -Force).Count -eq 0) { Remove-Item -LiteralPath $dir }
    }
    foreach ($name in $protected) { Remove-Item -LiteralPath (Join-Path $root $name) -Force -ErrorAction SilentlyContinue }
    Write-Host 'Da go DLS Editor. Cac tep va ban sao luu cua ban van duoc giu lai trong thu muc cai dat.'
} catch {
    Write-Host "Go cai dat chua hoan tat: $_"
    if (-not $Yes) { Read-Host 'Nhan Enter de dong' | Out-Null }
    exit 1
}
if (-not $Yes) { Read-Host 'Nhan Enter de dong' | Out-Null }
