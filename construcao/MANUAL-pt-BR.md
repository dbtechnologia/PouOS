# pouOS 0.1 — Manual rápido

## Menu de boot
- **PCs UEFI:** menu gráfico com ícones e nomes sempre visíveis. Use o mouse (se a placa-mãe permitir) ou as setas + Enter. Inicia sozinho em 5 segundos.
  - Piolho: iniciar o pouOS · Seta azul: instalar · Monitor verde: vídeo seguro · Terminal: modo texto · Seta laranja: limpar caches · Globo: trocar idioma (o menu inteiro muda) · Engrenagem: menu avançado.
  - Embaixo: Desligar, Reiniciar, Ajustes UEFI.
- **PCs só BIOS:** menu de texto traduzido, pelo teclado.

## Barra superior e Dock
- **Piolho (canto esquerdo):** Sobre este pouOS, Configuração do sistema, Forçar encerrar, Atualização de software, Abrir com Canivete; embaixo: Encerrar sessão, Repouso, Reiniciar, Desligar.
- **Rede (canto direito):** redes Wi-Fi (clique e digite a senha), cabo, internet pelo USB do celular, **VPN gratuita** (Riseup, um clique), importar VPN (.ovpn / WireGuard .conf), "Bloquear internet sem VPN" e Bluetooth (teclados, mouses, controles).
- **Dock:** Launchpad, apps e Lixeira. Ícones da área de trabalho ficam à direita, como no Mac.

## Atalhos (Meta = tecla Windows/Cmd)
| Ação | Atalho |
|---|---|
| Buscar (Spotlight) | Meta+Espaço |
| Fechar janela | Alt+F4 ou Meta+Q |
| Alternar apps | Alt+Tab |
| Minimizar | Meta+M |
| Visão geral (Mission Control) | Meta+W |
| Mostrar a mesa | Meta+D |
| Forçar encerrar | Meta+Alt+Esc |
| Captura de tela: área / tela inteira / ferramenta | Meta+Shift+4 / 3 / 5 |
| Texto ao vivo (copiar texto da tela) | Meta+Shift+T |
| Bloquear tela (sistema instalado) | Meta+Ctrl+Q |

## Apps do pouOS
- **Aparência e papel de parede:** claro, escuro ou automático; cor de destaque; tamanho grande, médio, pequeno ou mínimo; 60 papéis de parede (10 dinâmicos, que mudam com a hora do dia).
- **Atualização de software:** verifica sozinha a cada 24 h; botão "Atualizar tudo"; opção de instalar automaticamente.
- **Informações do sistema:** todo o hardware, drivers em uso, pacotes .kext; carregar um driver ou ativá-lo no boot.
- **Texto ao vivo:** copia o texto de uma área da tela, de imagens ou de vídeos (offline, 8 idiomas). Também no clique direito dos arquivos.
- **Abrir com Canivete:** abre ou instala programas de Windows, Linux (.deb, .rpm, AppImage) e FreeBSD; sugere primeiro a versão nativa.
- **PixelLab** (editor de imagens e fotos, quadro infinito, criação de imagens), **Directeur** (editor de vídeo) e **Sinusoïdale** (estação de áudio digital, MIDI, plugins LADSPA/LV2): já instalados, funcionam sem internet. Estão no menu de aplicativos e na pasta Aplicativos; arquivos `.sinus`, projetos do PixelLab e do Directeur abrem com um duplo clique.
- **Teclado virtual** e **Caracteres especiais** (kcharselect); gerenciador de fontes em Configuração do sistema > Fontes.

## Organização como no Mac
`/Applications` (apps), `/Users` (pastas pessoais), `/Volumes` (discos e pendrives), `/Library/Preferences` (ajustes em .plist), `/System/Library/Extensions` (drivers em pacotes .kext por fabricante e geração). Comando `pou-kext` para listar, carregar, criar, empacotar e instalar drivers.

## Desempenho
- Boot em potência máxima; depois de a área de trabalho abrir, o processador passa a ajustar a velocidade conforme o uso.
- Sistema instalado: reserva de memória no disco = 20% do espaço livre (2 a 64 GB), para evitar travamentos quando a RAM enche.
- O boot aprende com o uso e pré-carrega os arquivos necessários.
- Ao reiniciar, as janelas abertas voltam como estavam.

## Problemas comuns
- **Tela preta no boot:** escolha "Vídeo seguro".
- **Wi-Fi não aparece:** veja em Informações do sistema > Rede se a placa tem driver; se não, use "Carregar driver". Placas Broadcom recentes não têm driver no FreeBSD.
- **VPN não conecta:** a VPN gratuita precisa de internet funcionando; veja `/var/log/pou-vpn.log`.
- **Diagnóstico:** modo texto no menu de boot e o comando `pou-diagnostic`.
