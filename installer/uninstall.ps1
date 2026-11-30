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
    $adb = Join-Path $root 'runtime\platform-tools\adb.exe'
    foreach ($process in @(Get-Process -Name 'adb' -ErrorAction SilentlyContinue)) {
        if ($process.Path -and [IO.Path]::GetFullPath($process.Path) -ieq $adb) {
            Stop-Process -Id $process.Id -ErrorAction Stop
            if (-not $process.WaitForExit(5000)) { throw 'Khong the dung ADB. Hay dong cac chuong trinh dang dung ADB roi thu lai.' }
        }
    }
    Set-Location -LiteralPath ([IO.Path]::GetTempPath())
    # Keep the uninstaller and marker until all other files are removed so a failed uninstall can be retried.
    Get-ChildItem -LiteralPath $root -Force | Where-Object { $_.Name -notin @('uninstall.ps1', 'Go_cai_dat.bat', '.dls25-editor-install') } | ForEach-Object {
        Remove-Item -LiteralPath $_.FullName -Recurse -Force
    }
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
