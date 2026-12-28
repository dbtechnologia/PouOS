export HOME=/tmp/th QT_QPA_PLATFORM=offscreen; mkdir -p $HOME; cd $HOME
pixellab --cli modelos 2>&1 | tail -8
pixellab --cli gerar "flor vermelha" --tamanho 256x256 -o $HOME/g.png 2>&1 | tail -1; ls -la $HOME/g.png
pixellab --cli remover-fundo $HOME/g.png -o $HOME/rb.png 2>&1 | tail -1; ls -la $HOME/rb.png
pixellab --cli ampliar $HOME/g.png --fator 2 -o $HOME/up.png 2>&1 | tail -1; ls -la $HOME/up.png
pixellab --cli remover-texto $HOME/g.png -o $HOME/rt.png 2>&1 | tail -1; ls -la $HOME/rt.png
echo FIM
