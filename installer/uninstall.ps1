param([switch]$Yes)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath($PSScriptRoot).TrimEnd('\')
$marker = Join-Path $root '.dls25-editor-install'
$registry = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\DLS25Editor'
try {
    if ((Split-Path -Leaf $root) -cne 'DLS25Editor' -or
        -not (Test-Path -LiteralPath $marker -PathType Leaf) -or
        (Get-Content -LiteralPath $marker -Raw) -cne 'DLS25Editor-install-v1' -or
        ((Get-Item -LiteralPath $root -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Khong xac dinh duoc thu muc cai dat hop le.'
    }
    if (-not $Yes) {
        Write-Host "Dong DLS Editor truoc khi go. TOAN BO tep trong $root, bao gom ban sao luu va du lieu, se bi xoa vinh vien."
        if ((Read-Host 'Nhap YES de xoa toan bo va go cai dat') -cne 'YES') { return }
    }
    Set-Location -LiteralPath ([IO.Path]::GetTempPath())
    Remove-Item -LiteralPath $root -Recurse -Force
    if (Test-Path -LiteralPath $registry) {
        $installed = (Get-ItemProperty -LiteralPath $registry).InstallLocation
        if ($installed -and [IO.Path]::GetFullPath($installed).TrimEnd('\') -ieq $root) {
            Remove-Item -LiteralPath $registry -Force
        }
    }
    Write-Host 'Da go DLS Editor va xoa toan bo thu muc cai dat.'
} catch {
    Write-Host "Go cai dat chua hoan tat: $_"
    if (-not $Yes) { Read-Host 'Nhan Enter de dong' | Out-Null }
    exit 1
}
if (-not $Yes) { Read-Host 'Nhan Enter de dong' | Out-Null }
