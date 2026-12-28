#!/bin/sh
# teste dos 3 apps no Live (root)
export HOME=/tmp/th; mkdir -p $HOME; cd $HOME
echo "== versões"; pkg query '%n %v' pixellab directeur sinusoidale frei0r swhplugins swh-lv2 py312-onnxruntime 2>&1
echo "== sinusoidale"; /usr/local/bin/sinusoidale --version; ldd /usr/local/bin/sinusoidale | grep -c 'not found'
echo "== onnxruntime (não instalado)"; python3.12 -c "import onnxruntime" 2>&1 | tail -1
echo "== pixellab"; pixellab modelos 2>&1 | tail -8
pixellab gerar "flor vermelha" --tamanho 256x256 -o $HOME/g.png 2>&1 | tail -1; ls -la $HOME/g.png
pixellab remover-fundo $HOME/g.png -o $HOME/rb.png 2>&1 | tail -1; ls -la $HOME/rb.png
pixellab ampliar $HOME/g.png --fator 2 -o $HOME/up.png 2>&1 | tail -1; ls -la $HOME/up.png
echo "== directeur"; cd /usr/local/share/directeur && QT_QPA_PLATFORM=offscreen python3.12 -c "
import directeur, directeur.plugins as p
from directeur.qt import QtWidgets
print('directeur', directeur.__version__ if hasattr(directeur,'__version__') else '?', 'qt', QtWidgets.__name__)
p.export_paths(); fx=p.load_all(force=True)
print('plugins', {k:v for k,v in p.STATUS.items() if k!='errors'}, 'erros', len(p.STATUS['errors']))
" 2>&1 | tail -4
echo FIM
