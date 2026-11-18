# AVL-01: 로그인하면 키오스크가 자동 실행되도록 Windows 시작 프로그램 폴더에 바로 가기를 만든다.
#   설치:  powershell -ExecutionPolicy Bypass -File scripts\windows\install_autostart.ps1
#   제거:  powershell -ExecutionPolicy Bypass -File scripts\windows\install_autostart.ps1 -Remove
# 매장 PC는 Windows 자동 로그인도 켜 두어야 부팅만으로 화면이 뜬다(netplwiz 또는 설정 > 계정 > 로그인 옵션).
param([switch]$Remove)

$startup = [Environment]::GetFolderPath("Startup")
$link = Join-Path $startup "카페 키오스크.lnk"

if ($Remove) {
    if (Test-Path $link) { Remove-Item $link; Write-Host "자동 실행을 해제했습니다: $link" }
    else { Write-Host "등록된 자동 실행이 없습니다." }
    exit 0
}

$target = Join-Path $PSScriptRoot "start_kiosk.bat"
if (-not (Test-Path $target)) { Write-Error "start_kiosk.bat을 찾지 못했습니다: $target"; exit 1 }

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = $target
$shortcut.WorkingDirectory = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$shortcut.WindowStyle = 7   # 최소화
$shortcut.Save()
Write-Host "자동 실행을 등록했습니다: $link"
