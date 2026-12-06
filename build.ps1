$ErrorActionPreference = "Stop"
Write-Host "[1/4] Очистка старой сборки..." -ForegroundColor Cyan
Remove-Item "build", "dist", "SERAPHIM.spec" -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "[2/4] Сборка SERAPHIM.exe с метаданными автора..." -ForegroundColor Cyan
pyinstaller --noconsole --onefile --icon="SeraphimAPP.ico" --add-data "SeraphimAPP.ico;." --collect-all customtkinter --version-file=version.txt --name "SERAPHIM" seraphim.py

Write-Host "[3/4] Генерация контрольных сумм (SHA-256 / SHA-1 / MD5)..." -ForegroundColor Cyan
$f = "dist\SERAPHIM.exe"
$s256 = (Get-FileHash $f -Algorithm SHA256).Hash
$s1   = (Get-FileHash $f -Algorithm SHA1).Hash
$m5   = (Get-FileHash $f -Algorithm MD5).Hash
$sz   = [math]::Round((Get-Item $f).Length / 1MB, 2)

@(
    "File:    SERAPHIM.exe"
    "Size:    $sz MB"
    "SHA-256: $s256"
    "SHA-1:   $s1"
    "MD5:     $m5"
) | Set-Content "dist\checksums.txt" -Encoding UTF8

Write-Host "[4/4] Удаление временного мусора..." -ForegroundColor Cyan
Remove-Item "build", "SERAPHIM.spec" -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "`n[Готово!] Файлы в папке dist:" -ForegroundColor Green
Get-Content "dist\checksums.txt"
explorer dist



