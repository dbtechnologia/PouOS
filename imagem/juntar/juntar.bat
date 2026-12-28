@echo off
rem pouOS 1.0 — junta as partes e extrai pouos-1.0.img (Windows 10 e 11: tar.exe do sistema)
cd /d "%~dp0"
echo pouOS 1.0 - juntando as partes...
copy /b pouos-1.0.img.tar.xz.0* pouos-1.0.img.tar.xz >nul || goto erro
echo Extraindo (alguns minutos)...
tar -xf pouos-1.0.img.tar.xz || goto erro
del pouos-1.0.img.tar.xz
echo Conferindo...
powershell -NoProfile -Command "$h=(Get-FileHash pouos-1.0.img -Algorithm SHA256).Hash.ToLower(); if ((Select-String -Path SHA256SUMS -Pattern (' pouos-1.0.img$')).Line -like ($h+'*')) {'pouos-1.0.img conferida.'} else {'pouos-1.0.img NAO confere'; exit 1}" || goto erro
echo Pronto: pouos-1.0.img - grave com o Rufus em modo DD ou o balenaEtcher.
pause
exit /b 0
:erro
echo Erro. Baixe de novo todas as partes da Release e tente outra vez.
pause
exit /b 1
