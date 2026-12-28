# pouOS 1.0 — Manual rápido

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
- **Teclado virtual** e **Caracteres especiais** (kcharselect); gerenciador de fontes em Configuração do sistema > Fontes.

## Organização como no Mac
`/Applications` (apps), `/Users` (pastas pessoais), `/Volumes` (discos e pendrives), `/Library/Preferences` (ajustes em .plist), `/System/Library/Extensions` (drivers em pacotes .kext por fabricante e geração). Comando `pou-kext` para listar, carregar, criar, empacotar e instalar drivers.

## Desempenho
- Boot em potência máxima; depois de a área de trabalho abrir, o processador passa a ajustar a velocidade conforme o uso.
- Sistema instalado: reserva de memória no disco = 20% do espaço livre (2 a 64 GB), para evitar travamentos quando a RAM enche.
- O boot aprende com o uso e pré-carrega os arquivos necessários.
- Ao reiniciar, as janelas abertas voltam como estavam.

## Camadas do pouOS: Canivete, Eau, Flacon, Crossfade
- **Canivete** abre qualquer programa: nativo FreeBSD, Linux (camada Debian embutida) ou Windows (Wine). Programas só de macOS não rodam; veja alternativas em Réglages > Canivete.
- **Eau** é a cadeia gráfica (Vulkan, OpenGL, software) com troca automática; **Flacon** é a reserva de armazenamento que evita travamentos; **Crossfade** descreve a linhagem de sistemas (FreeBSD, BSD, NeXTSTEP, Mach, Rhapsody, Darwin) e o que cada um acrescenta ou não.
- Réglages > Canivete, Eau & Flacon mostra o uso em tempo real e o botão **Medir o ganho**, que compara com e sem cada camada na sua máquina e guarda o resultado com data. Nenhum número aparece antes de você medir.

## Compatibilidade: Macs, Wi-Fi, formatos
- Ao instalar em um Mac, a tela do disco mostra um aviso com o que funciona ou não. Macs com chip T2 (2018-2020) exigem confirmação; Macs com chip Apple (M1 em diante) não são suportados.
- O pouOS não instala dentro de APFS: reduza o macOS antes (Utilitário de Disco) e use "Ao lado", ou apague o disco. Para iniciar depois, segure a tecla Option.
- Wi-Fi sem driver FreeBSD (típico de Macs, Broadcom) é ativado pelo **Wifibox** (driver Linux numa pequena máquina virtual). É experimental, atende uma placa PCI (USB não) e exige IOMMU. Tenha um cabo Ethernet para a primeira conexão.
- Réglages > Canivete, Eau & Flacon > "Compatibilidade deste computador" mostra o veredito para a sua máquina.
- Formatos: HFS+, APFS (leitura), .dmg, plist, NTFS, exFAT, ext2/3/4, iPhone (usbmuxd/ifuse) e codecs (ffmpeg, gstreamer) estão incluídos.

## Loja e atualizações
- Loja: Explorar, Instaladas e Atualizações. Clique num aplicativo para ver a ficha (descrição, licença, tamanho, site). Filtros por categoria e por compatibilidade (Windows/Wine, Mac e formatos Apple, Pilotes e hardware, Codecs e formatos); a busca entende "mac", "windows", "wifi", "dmg", "exe".
- Sem internet o catálogo continua navegável; instalar e atualizar exige conexão. No Live, instalações só persistem com a partição "pou-persist".
- A língua escolhida em Réglages > Língua vale para todo o sistema, como no menu de boot.

## Idioma do sistema (igual ao menu de boot)
Trocar o idioma em qualquer lugar do pouOS (menu de boot, tela de boas-vindas, instalador ou Ajustes do Sistema > Idioma e região) faz o mesmo: idioma de todo o sistema, teclado, moeda e formatos (data, números) e fuso horário passam para o idioma escolhido. A sessão é reaberta sozinha para tudo aparecer traduzido; no instalador, ele volta à primeira etapa já no novo idioma. Durante a instalação o seletor fica bloqueado. No sistema instalado, o fuso escolhido na instalação é mantido.

## VPN por país
Ajustes do Sistema > VPN (ou o menu de rede na barra) > **VPN por país**: escolha só o país e clique em Conectar. O pouOS baixa a lista do VPN Gate (projeto da Universidade de Tsukuba, servidores públicos de voluntários, formato OpenVPN), escolhe os melhores servidores daquele país e tenta o próximo se um não responder (até 5). Funciona por Wi-Fi, cabo ou celular em USB, porque a VPN sobe sobre a conexão ativa. "Bloquear internet sem VPN" corta tudo se a VPN cair. Cuidado: são servidores de voluntários, a velocidade varia e eles podem guardar registros; para dados sensíveis use uma VPN de confiança (Importar configuração). A primeira lista precisa de internet; depois fica guardada.

## Telas e portas de vídeo
O pouOS detecta sozinho monitores em VGA, DVI, HDMI, DisplayPort e USB-C/Thunderbolt em modo DisplayPort: liga a tela nova no modo nativo com a maior taxa de atualização e, se o monitor declarar áudio, leva o som para ele (volta ao anterior ao desconectar). A qualidade do áudio segue o que o monitor anuncia (frequência até 192 kHz, 24 bits, canais). Em Ajustes do Sistema > Telas: modo de cada tela, "Só esta tela", Estender, Duplicar, "Resolução máxima" e, em "Ajustes avançados", rotação, escala e posição (KDE). Limites: telas DisplayLink (USB) e docks Thunderbolt que não entregam saída de vídeo à placa gráfica não funcionam no FreeBSD; o som multicanal depende do aplicativo.

## Wi-Fi dinâmico (sinal fraco)
A cada 5 s o pouOS lê o sinal real do Wi-Fi. Com sinal fraco (-72 dBm ou pior) ele desliga a economia de energia do rádio e busca um ponto de acesso melhor em segundo plano; com o sinal recuperado (-66 dBm ou melhor) volta ao normal. É só ajuste de software reversível: **não aumenta o ganho da antena nem a potência de transmissão** (limites do hardware e da lei) e não promete percentual de desempenho. Além disso: se o sinal cai rápido (você está se afastando do roteador), a busca por um ponto de acesso melhor começa antes do sinal ficar fraco; e se o sinal parece bom mas o roteador deixa de responder 3 vezes seguidas, o Wi-Fi se reassocia sozinho (no máximo uma vez a cada 2 minutos). O Bluetooth não tem controle dinâmico de potência no FreeBSD. Registro em /var/log/pou-antenne.log.

## Problemas comuns
- **Tela preta no boot:** escolha "Vídeo seguro".
- **Wi-Fi não aparece:** veja em Informações do sistema > Rede se a placa tem driver; se não, use "Carregar driver". Placas Broadcom não têm driver no FreeBSD: o pouOS tenta o Wifibox (veja Compatibilidade); sem ele, use cabo Ethernet ou um adaptador Wi-Fi USB compatível.
- **VPN não conecta:** a VPN gratuita precisa de internet funcionando; veja `/var/log/pou-vpn.log`.
- **Diagnóstico:** modo texto no menu de boot e o comando `pou-diagnostic`.
