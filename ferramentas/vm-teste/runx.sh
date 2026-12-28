#!/bin/sh
# runx.sh app... : lança um aplicativo como usuário "pou" na sessão real, sem variáveis de teste
unset QT_QPA_PLATFORM HOME
export DISPLAY=:0 HOME=/home/pou
exec "$@"
