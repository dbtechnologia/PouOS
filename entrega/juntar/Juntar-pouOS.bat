@echo off
rem Juntar-pouOS (Windows 10/11): junta as partes e recria a ISO do pouOS.
rem Coloque este arquivo na mesma pasta das partes e de dois cliques.
chcp 65001 >nul
cd /d "%~dp0"
if not exist pouos-0.1-amd64.part00.tar.xz (
  echo Nenhuma parte encontrada nesta pasta.
  pause & exit /b 1
)
if exist pouos-0.1-amd64.iso del pouos-0.1-amd64.iso
for %%P in (pouos-0.1-amd64.part*.tar.xz) do (
  echo Descompactando %%P ...
  tar -xJf %%P || (echo O tar do Windows nao abriu %%P. Use o 7-Zip. & pause & exit /b 1)
)
echo Juntando os pedacos...
copy /b pouos-0.1-amd64.iso.piece* pouos-0.1-amd64.iso >nul || (echo Erro ao juntar. & pause & exit /b 1)
del pouos-0.1-amd64.iso.piece*
echo Conferindo a integridade...
type pouos-0.1-amd64.iso.sha256
certutil -hashfile pouos-0.1-amd64.iso SHA256 | findstr /v ":"
echo Se os dois codigos acima forem iguais, a ISO esta integra.
pause
