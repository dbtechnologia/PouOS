# Pendente para a próxima sessão — "A instalação falhou" com log que termina em "Installation terminée" (relato 16/12 21h30)

Relato: foto do Dell, edição 64 bits (Plasma), instalação em pendrive/disco USB (da1), idioma pt-BR. A janela "A instalação falhou" mostra o fim do log, e ele termina normalmente:
- `newfs` (cópias do superbloco: 74266176…108838272);
- cópia, configuração, "support amovible (usb) : démarrage portable";
- `active set on da1`, `partcode written to da1p2`, `bootcode written to da1`;
- BIOS escrito, UEFI, `refind.conf OK`, "Finalisation", "Installation terminée".

Atrás da janela, no quadro do diário, aparecem erros do tar:
`tar: ./usr/local/share/wallpapers/pouOS-…-Glacier-Lumière/contents/images/: Can't translate pathname './usr/local/share/…'`

## O que já se sabe (leitura do código da ISO 16/12, sha256 4b3cca29…)
- `pouos-assistant` (`installation_finie`) mostra o erro sempre que o processo (`doas pou-install --auto conf`) termina com código ≠ 0.
- A janela não trouxe a linha "ERREUR … (code N)" que o trap de `pou-install` imprime quando o rc ≠ 0. Ou seja, o script provavelmente chegou ao `exit 0` final (linha ~640), e o código ≠ 0 veio de outro lugar: doas, QProcess/crash ou um segundo processo.
- A cópia é `tar -C $SRC -cf - … . | tar -C $CIBLE -xpf - 2>>$LOG` (linha ~418). O tar do FreeBSD (libarchive) sem locale UTF-8 não converte nomes com acento ("Lumière", "Montée"…) → "Can't translate pathname". Esses arquivos/pastas NÃO são copiados: papéis de parede e talvez outros arquivos com acento faltarão no sistema instalado. Como só o status do último tar da pipeline conta, isso passa despercebido (ou, se o tar de extração falhar, `set -e` pode encerrar).

## Soluções a aplicar (64 e 32 bits, sem mudar nada além disso)
1. **Locale da cópia:** `export LC_ALL=C.UTF-8` (ou `en_US.UTF-8`) no começo de `pou-install`, e nos dois `tar` da cópia. Alternativa: `cpdup`/`rsync -aHAX` ou `tar --options hdrcharset=BINARY`. Depois, conferir que nenhum caminho com acento falta: comparar `find | wc -l` entre a origem e o destino e registrar a diferença no log.
2. **Status de cada lado da pipeline:** gravar o status dos dois tar (arquivo de status ou `set -o pipefail` no sh do FreeBSD 14+/15). Avisar só em erro real e copiar de novo os arquivos que falharam.
3. **Código de saída:** identificar a origem do código ≠ 0 com "Installation terminée". Reproduzir na VM com `pouos-assistant` (doas + QProcess):
   - gravar `$?` final num arquivo (`/tmp/pou-install.rc`);
   - no `installation_finie`, registrar `code` e `_statut` (CrashExit);
   - checar o `doas.conf` (persist/nopass e ambiente);
   - checar o subshell de progresso em segundo plano (`while sleep 5`), que pode sobreviver e segurar a saída: matá-lo com `kill %1`/`wait` antes do `exit 0`;
   - checar o `umount "$SRC"` duplicado (linha ~423 e trap).
4. **Interface:** se o log contém "Installation terminée" e o `/tmp/pou-install.rc` vale 0, tratar como sucesso. Mostrar o erro real (linha ERREUR e as primeiras linhas de erro do tar), não só o fim do log.
5. **Testar na VM:** instalação USB (EHCI) e em disco interno, BIOS e UEFI, 64 e 32 bits. Conferir que o instalado inicia sozinho e que os arquivos com acento existem no destino (`ls /usr/local/share/wallpapers | grep -c è`).
6. **Pendrive de 16/12 já instalado:** provavelmente inicia, mas sem os arquivos de nomes acentuados. Orientar o Guilherme a reinstalar depois da correção.

# Mais pendências (relato 16/12 21h50)

## A. Menu de boot: opções 10, 11 e 12 inacessíveis
- Relato: o menu de boot ainda tem itens numerados 10, 11 e 12, e não existe tecla para eles. Em 13/12 as Opções (O) e Reiniciar (R) passaram a funcionar por letra, mas ainda há itens com número ≥ 10 em algum menu (principal, submenu 64/32, Opções avançadas ou o menu UEFI/rEFInd?).
- Corrigir (64 e 32 bits, BIOS e UEFI, mesmo layout):
  - no máximo 9 itens numerados por menu (1–9); os demais com tecla de letra própria, mostrada no texto (como « (O) »);
  - ou agrupar em submenus;
  - conferir `/boot/lua/local.lua` e `menu.lua` (alias de tecla `alias`/`keys` em cada entrada) e as entradas do rEFInd (atalhos `hotkey`).
- Testar na VM cada item pela tecla, nas 9 línguas.

## B. O menu da mídia de instalação não abre o sistema instalado
- Pedido repetido desde 10–11/12; a entrega de 16/12 ainda não resolve no PC dele.
- Investigar no Dell (BIOS legado e UEFI) e na VM, com o instalado em disco interno E em USB/cartão:
  - o item « Iniciar o pouOS instalado » encontra o disco? `local.lua`: busca por GPT label/`pouOS`, `currdev` e `vfs.root.mountfrom`;
  - o loader BIOS só enxerga os discos que o BIOS expõe (`lsdev`), então o USB instalado pode não aparecer;
  - UEFI: entrada no rEFInd (scan de `EFI/pouOS` no ESP do instalado e `also_scan_dirs`);
  - ZFS (`bootenv` `pouOS/ROOT/default`) × UFS: `rootdev` e `kernel` do instalado (`/boot/kernel` do disco certo, não o da mídia);
  - submenu 64/32;
  - mensagens de erro na tela, em vez de voltar ao menu em silêncio.
- Relacionado à pendência do instalador acima: se a instalação « falhou » por código de saída, conferir que o loader e o `/boot` do instalado estão completos (arquivos com acento não copiados não afetam o boot, mas checar).
- Aceite: na VM e no Dell, a mídia lista e inicia o instalado (BIOS e UEFI, disco interno e USB, 64 e 32 bits), e o instalado inicia sozinho e mostra a mídia quando conectada.

# Mais pendências (relato 16/12 22h11) — sistema INSTALADO muito lento

## C. Live flui bem; o INSTALADO está absurdamente lento, praticamente inutilizável
- Primeiro diagnosticar no instalado (VM com disco interno + relato do Dell), comparando com o Live:
  - o que só existe no Live (`pou_precharge`, bootcache, caches pré-gerados de MIME/ícones/ksycoca, Directeur, Cascata) e não é copiado ou ativado no instalado;
  - serviços que rodam em dobro;
  - `pou-detect` e o perfil de hardware (`/var/db/pou/profil` foi excluído da cópia: `--exclude ./var/db/pou`) → Governador/Flacon/Eau sem perfil;
  - ZFS ARC × RAM ≤ 8 GB; disco HDD (read_max, TRIM);
  - swap ausente; `kern.ipc.shm_use_phys`;
  - drm-kmod/i915kms não carregado no instalado → renderização por software (llvmpipe), que é a causa clássica de lentidão extrema;
  - sysctl e loader.conf do instalado diferentes dos do Live;
  - ccache/ldconfig hints; fontes (fc-cache); ksycoca;
  - arquivos não copiados pelo tar (nomes com acento, ver item 1).
- Medir antes e depois: boot até o desktop, abertura de apps (Firefox, Ajustes, Sinusoïdale, Directeur, PixelLab), CPU/RAM em repouso, quadros/s da interface.

## D. Aprimorar Governador do Sistema, Crossfade, Canivete, Flacon e Eau (64 e 32 bits, Live e instalado)
- Fluidez de todos os menus, janelas, vídeos, áudios, conexões e conectividade, de acordo com as novas implementações.
- Inteligências mais dinâmicas, autônomas e integradas entre si, gerenciando com foco numa interface gráfica levíssima: ganho máximo de desempenho e qualidade, sem glitch.
- Buffers organizados, grandes o suficiente e super-rápidos, com pré-carregamento perfeito e estável de recursos e elementos, dimensionados pela RAM, pelo disco e pela GPU, sem causar troca (swap) nem atrasar o boot.
- Áudio e vídeo priorizando SEMPRE qualidade lossless:
  - áudio: 48/96 kHz, 24 bits quando o hardware permitir, sem reamostragem desnecessária (virtual_oss/PulseAudio), ALAC/FLAC preferidos;
  - vídeo: decodificação por hardware sem perda de qualidade, sem reescala ruim.
- Integrar ao máximo, de forma inteligente, todas as ferramentas e aplicativos ao pouOS, aprimorando ainda mais o padrão de comportamento em todo o sistema.
- Manter a identidade e o padrão pouOS (mac style), sem remover nada.

## E. Volume e brilho devem lembrar o ponto onde pararam
- Botão de volume, fader de volume nos menus, faders e teclas de brilho: registrar o último valor e mantê-lo após reiniciar, trocar de sessão ou religar, até que o usuário mude.
- Nada pode zerar ou reiniciar o valor sozinho: conferir pou-touches, pou-luminosite-aide, Plasma (PowerDevil/plasma-pa), XFCE (xfce4-pulseaudio-plugin, xfpm), mixer do OSS (`mixer` + `/var/db/mixer-state`), sysctl de backlight; restaurar no login e no boot.
- 64 e 32 bits, Live com permanência e instalado.

## Ordem sugerida para a próxima sessão
1. Instalador: falso "falhou" e cópia UTF-8.
2. Boot do instalado pela mídia e sozinho.
3. Menu de boot: itens 10–12.
4. Lentidão do instalado.
5. Volume e brilho persistentes.
6. Otimização das 5 tecnologias.
7. Testes na VM (Live e instalado, 64 e 32 bits).
8. Entrega completa e organizada.

Meta pedida por ele: "o melhor sistema do mundo na próxima sessão, otimizado ao máximo, mantendo a identidade e o padrão pouOS".

# Mais pendências (relato 16/12 22h23)

## F. Hibernação e suspensão: entrar e voltar
- Aprimorar o comportamento ao entrar e ao voltar (64 e 32 bits, Live e instalado).
- A volta deve ser rápida, sem glitch, sem tela preta, sem a tela "reiniciando" e sem pedir login duas vezes. Etapas, nesta ordem:
  1. retorno da tela: vídeo/DRM (i915kms, `hw.acpi.reset_video`, `kern.vt.suspendswitch`), brilho no último valor;
  2. tela de bloqueio/login pouOS: kscreenlocker no 64, light-locker/xfce4-screensaver no 32;
  3. volta dos recursos: áudio no mesmo volume e dispositivo (virtual_oss/OSS), Wi-Fi/Ethernet/Bluetooth religados e reconectados (wpa_supplicant, `pou-reseau`, `hcsecd`), USB e mouse 32 bits, discos montados;
  4. volta do ambiente e do sistema: janelas e apps como estavam, Governador/Flacon/Eau retomando o perfil certo, relógio sincronizado.
- No FreeBSD a "hibernação" real em disco (S4) não existe; o que há é a suspensão S3 (`acpiconf -s 3`, `zzz`). Definir o que pouOS oferece como "hibernar" de forma honesta (S3 com proteção ou outra solução) e mostrar só opções que funcionam naquele hardware (`hw.acpi.supported_sleep_state`).
- Scripts `/etc/rc.suspend` e `/etc/rc.resume`, devd (ACPI lid/button), `pou-session` (ações), PowerDevil (64) e xfce4-power-manager (32): integrar com o padrão pouOS.
- Testar na VM (`system_powerdown`/`system_wakeup` do QEMU) e no Dell N4050 (Intel HD 3000, AR9287).

# Mais pendências (relato 16/12 22h35)

## G. Mouse USB e Bluetooth em todos os modos de boot
- Mouse USB, mouse/teclado Bluetooth e touchpad funcionando em BIOS e UEFI, Live e instalado, 64 e 32 bits, inclusive no menu do instalador.
- Histórico: no 32 bits o mouse USB já falhou no PC dele.
- Conferir hms/hkbd/hmt/ums/usbhid carregados cedo (loader.conf/pou_kld32), moused, evdev (`kern.evdev.rcpt_mask`), libinput no Xorg; Bluetooth: hcsecd/bthidd, firmware iwmbt/Realtek, pareamento salvo e reconexão automática no boot e após suspender.

## H. Aprendizado e restauração de sessão
- O sistema deve aprender com o uso de forma mais inteligente e detalhada.
- Restaurar o tema claro/escuro da sessão anterior.
- Ao reiniciar, fazer logoff, trocar de usuário ou desligar, perguntar se o usuário quer reabrir a mesma sessão (apps e janelas) da próxima vez. A pergunta segue o estilo mac « Reabrir janelas ao entrar novamente » e a escolha fica salva.
- Salvar ao fim de cada sessão todas as configurações que funcionam: tema, volume, brilho, rede, Bluetooth, telas, idioma, papel de parede/Cascata, apps abertos.
- Integrar com o aprendizado do Governador (`gouverneur-appris.json`).
- Vale no Live com permanência e no instalado, 64 e 32 bits.

## I. Traduções
- Revisar e completar as 9 línguas (fr, pt-BR, pt, es, it, de, pl, ja, en) em todas as ferramentas pouOS, aplicativos (Directeur, Sinusoïdale, PixelLab), menus, boot, instalador, Ajustes, Loja e manuais.
- Sem textos misturados (por exemplo, as mensagens do instalador em francês dentro da interface em português, vistas na foto de 16/12).

## I-bis. Tradução do instalador e do processo de instalação (pedido 16/12 22h36)
- Assistente (`pouos-assistant`), `pou-install` e o utilitário de disco: todas as telas, passos, barra de progresso, mensagens de erro/sucesso, perguntas (reiniciar etc.), o registro mostrado ao usuário e os diálogos `dlg` nas 9 línguas.
- Hoje as etapas e o registro saem em francês (« Copie du système », « Installation terminée ») dentro da interface em português.
- Seguir o idioma escolhido no instalador e trocar ao vivo. As mensagens técnicas de ferramentas (gpart, newfs, tar) ficam no registro detalhado, com um resumo traduzido para o usuário.

## J. Manual e suporte ao usuário
- Atualizar o manual (`share/pou/manuel`) e o suporte com TODAS as ferramentas, recursos, aplicativos, tecnologias e sistemas, de forma realmente útil para o usuário comum: como usar todo o pouOS, passo a passo.
- Organização intuitiva:
  - começar;
  - Live e instalação;
  - área de trabalho;
  - apps;
  - Flacon / Eau / Governador / Crossfade / Canivete;
  - internet e dispositivos;
  - som e vídeo;
  - contas e backup;
  - problemas comuns;
  - glossário.
- Com busca, nas 9 línguas, acessível pelo menu, pela Ajuda e pelo « Sobre este pouOS ».

## K. Integração das contas (pedido 16/12 22h40)
- Aprimorar a integração das contas do usuário logado (contas de internet de Ajustes › Contas: Google, Microsoft, Yahoo, iCloud, Proton etc.; conta local) com os aplicativos e com todo o sistema.
  - Agenda, Contatos, Correio e Senhas (chaveiro) atualizados sozinhos ao adicionar ou remover uma conta (pedido de 10/12, que no 64 bits ainda fechava Agenda/Contatos).
  - Navegador, arquivos na nuvem, foto e nome do usuário no menu, login e « Sobre ».
  - Directeur, Sinusoïdale e PixelLab usando a pasta e as preferências do usuário.
  - Backup e home compartilhada.
- Senhas só no chaveiro (KWallet no 64, gnome-keyring no 32), sem pedir senha duas vezes, por usuário, nas 9 línguas, no Live com permanência e no instalado.
- Testar adicionar e remover conta e conferir cada app.

## L. Autodetecção e auto-organização (pedido 16/12 22h45)
- Aprimorar a inteligência de autodetecção e auto-organização do boot, da inicialização e da abertura de menus, janelas e aplicativos.
- Boot:
  - pou-detect mais completo (perfil salvo e reaproveitado; refeito só quando o hardware muda);
  - drivers e firmware certos carregados uma vez;
  - ordem de serviços aprendida (paralela, rcorder sem ciclos).
- Sessão:
  - pré-carregamento aprendido por usuário (bootcache e precharge reordenados pelo uso real, não só no build);
  - caches (ksycoca, ícones, fontes, MIME) válidos no instalado.
- Menus, janelas e apps:
  - abrir já preparados (apps habituais pré-lidos em segundo plano pelo Governador quando ocioso);
  - posição e tamanho de janelas lembrados;
  - menus sem atraso.
- Medir antes e depois, no Live e no instalado, em 64 e 32 bits.

## M. Sinusoïdale travou o sistema INSTALADO depois de algum tempo de uso (relato 16/12 22h59)
- Nada deveria travar o sistema. Todos os recursos, aplicativos e tecnologias devem rodar "engarrafados" (isolados), com limites que protegem o sistema operacional e a interface.
- Investigar:
  - thread de áudio em tempo real (rtprio) ou laço sem pausa;
  - vazamento de memória → swap;
  - virtual_oss/OSS com buffer mínimo (Flacon: `hw.snd.latency 2` com áudio ativo);
  - prioridade dada pelo Governador;
  - renderização por software (llvmpipe) no instalado (ligado ao item C).
- Implementar o isolamento "Flacon/garrafa" por app no pouOS:
  - rctl/racct: limites de memória, CPU e processos por app/usuário (`kern.racct.enable=1` no loader);
  - cpuset reservando núcleo/tempo para a interface (Xorg/kwin/plasmashell/xfwm);
  - nice/idprio para tarefas pesadas;
  - teto de rtprio;
  - OOM sem matar a sessão;
  - Capsicum/jail leve onde couber.
- Integrar ao Governador: detectar app travando a máquina e rebaixar ou limitar em vez de deixar congelar; aviso amigável.
- Testar Sinusoïdale, Directeur e PixelLab por horas no instalado e no Live, em 64 e 32 bits.

## N. Padrões do menu superior e do Dock (pedido 16/12 23h01)
- Por padrão do sistema:
  - o botão de menu da barra superior (piolho) abre o « Menu de aplicativos » (lista por categorias);
  - o ícone do Dock abre o « Lançador de aplicativos » (Launchpad em grade).
- Vale para todos os usuários novos, para o Live e para o instalado (plasma-disposition.js e configurações padrão do Plasma no 64; equivalentes do painel XFCE/Plank no 32).
- Não sobrescrever a escolha que o usuário já fez.
- Conferir que as duas opções continuam selecionáveis nos Ajustes.

## O. Ícone oficial do pouOS (pedido 16/12 23h04)
- A ilustração correta do ícone do pouOS é a do botão do menu superior (`share/pou/pou-menu.png` / `pou-menu-clair.png`; conferir também `pou-louse.svg`).
- Ela deve ser a ilustração padrão em todos os lugares, com variação de tamanho e de cor para cada situação (claro/escuro, monocromática, colorida):
  - janelas (Sobre, Boas-vindas/instalador, Ajustes);
  - telas personalizadas (splash do Plasma, tela de sair/desligar, logo do núcleo/vt, imagens do carregador, banners do menu UEFI);
  - menus (boot BIOS e UEFI, menu superior, Dock);
  - logins (SDDM, LightDM e tela de bloqueio);
  - mídias (ícones do volume instalador/disco), favicon e documentação/manual;
  - imagens do Instagram, se ele pedir de novo.
- Aprimorar a qualidade da ilustração para cada situação:
  - redesenhar em vetor (SVG) fiel à do menu superior;
  - gerar PNG nítidos por tamanho (16, 24, 32, 48, 64, 128, 256, 512, 1024) e a versão 1 bit para o núcleo;
  - versões clara e escura com contraste;
  - sem serrilhado.
- Referência enviada por ele (foto 16/12 23h05, canto do menu superior no Dell): é o piolho branco do botão do menu.
  - Antenas em « Y » sobre uma cabeça pequena.
  - Corpo oval com faixas horizontais (aspecto de escada) e 3 patas retas de cada lado.
  - Contorno simples, sem preenchimento colorido, monocromático claro sobre a barra escura.
  - Corresponde a `share/pou/pou-menu.png` e `pou-menu-clair.png`, que são a fonte da verdade: extrair dos arquivos da ISO e vetorizar a partir deles.
  - Na foto, no tamanho da barra, ele aparece serrilhado: gerar versões nítidas em alta definição (HiDPI) para a barra.
- Substituir a « pouos-logo » antiga (diferente da do menu) onde ela aparecer, sem mudar o layout mac style.

## P. Aproveitar a família Darwin / Rhapsody (pedido 16/12 23h29)
Conversa de referência de 16/12 23h24. Fontes:
- PureDarwin 2026.12 (13/12/2026): Darwin 25.5, x86-64/QEMU/ARM, Wayland, drivers GPU do Linux, alguns apps do macOS sem modificação (Firefox), sem SDK da Apple;
- OpenDarwin (2002–2006), GNU-Darwin, ravynOS (FreeBSD + compatibilidade/visual macOS), Darling (darling-dmg já no pouOS).

**Sem trocar a base FreeBSD.** Aproveitar:
1. **Canivete — camada Mac:**
   - leitura de HFS+ (hfsutils/fusefs-hfsfuse) e de APFS (apfs-fuse, só leitura);
   - .dmg (darling-dmg, dmg2img);
   - .app/.pkg: extrair e mostrar conteúdo;
   - estudar a camada do PureDarwin/Darling para rodar binários Mach-O simples no futuro (registrar como experimental, sem prometer);
   - página do Canivete nos Ajustes mostrando « Mac (Darwin) » ao lado de Windows (Wine) e Linux.
2. **Formatos e drivers Apple:**
   - ALAC, .caf/.aif, .mov, .rtf (já pedidos);
   - plist binário/XML (plutil equivalente: `pou-plist`, Python plistlib) nos Ajustes e no Finder/arquivos;
   - usbmuxd (iPhone/iPad), asmctl, xapsd (Macs).
3. **Inspiração de comportamento e estrutura:**
   - pastas no estilo Mac (/Applications, Library/Preferences .plist, já usadas pelo pouOS) consistentes em todo o sistema;
   - pacotes .app do pouOS;
   - launchd-like: estudar ideias do launchd/Darwin para a auto-organização de serviços do item L, sem trocar o rc do FreeBSD.
4. **« Sobre este pouOS »:**
   - nova seção « Origens e compatibilidade »: base FreeBSD 15.1/14.5, mescla Crossfade (NetBSD/OpenBSD), Canivete (Windows/Linux/Mac-Darwin);
   - créditos e licenças: KDE « Next » (CC-BY-SA, Cascata), Darling, hfsutils, apfs-fuse, PureDarwin como referência;
   - status honesto do que é leitura/experimental;
   - nas 9 línguas, sem barra horizontal.
5. **Manual (J):** capítulo « Arquivos e discos do Mac » e « Programas de outros sistemas (Canivete) ».
6. **Licenças:**
   - APSL 2.0 (Darwin) × BSD (pouOS): não copiar código APSL para dentro do pouOS sem avaliar;
   - preferir ferramentas BSD/MIT/GPL empacotadas separadas e registrar em « Sobre ».
- Vale para 64 e 32 bits (no 32 só o que existir para i386).

## Q. Misturas Darwin no Crossfade e no Canivete + árvore de sistemas e tecnologias (pedido 16/12 23h53)
- Implementar da forma mais completa possível, mantendo o padrão pouOS e sem retirar nada.
- **Crossfade (dentro do sistema):**
  - libdispatch/Grand Central Dispatch: usado pelo Governador e pelos apps para dividir trabalho entre núcleos;
  - mDNSResponder/Bonjour: descoberta de impressoras, compartilhamentos e aparelhos Apple, integrada a Rede/Ajustes e ao gerenciador de arquivos;
  - lógica de serviços sob demanda inspirada no launchd, aplicada ao rc do FreeBSD (item L), sem trocar o init;
  - ferramentas .plist (`pou-plist`) e comandos Darwin úteis;
  - somam-se às peças NetBSD/OpenBSD já previstas.
- **Canivete (de fora):**
  - Mac: HFS+, APFS (leitura), .dmg, .app/.pkg, Mach-O experimental (Darling/PureDarwin como estudo);
  - Windows: Wine + DXVK;
  - Linux: Debian/Ubuntu via Linuxulator.
- **Integração entre tecnologias:**
  - Governador usa GCD e aprende; Flacon dimensiona buffers para as camadas do Canivete; Eau dá o perfil gráfico a cada camada; Crossfade registra a origem de cada peça;
  - tudo com isolamento « engarrafado » (item M).
- **« Sobre este pouOS » e janelas correspondentes (páginas Crossfade e Canivete nos Ajustes):**
  - atualizar as marcações e o detalhamento da ÁRVORE DE SISTEMAS E TECNOLOGIAS: FreeBSD (base) ← NetBSD / OpenBSD / Darwin (Crossfade) | Windows / Linux / Mac (Canivete) | Flacon / Eau / Governador;
  - peças de outros sistemas que estão de fato instaladas e funcionando no pouOS ficam marcadas como « nativas / implementadas », conforme o critério do Guilherme;
  - condição a respeitar: marcar só o que estiver presente e testado na ISO entregue; o que for parcial aparece como « leitura » ou « experimental » (por exemplo APFS só leitura, apps Mach-O), para o usuário não ser enganado;
  - versão e origem de cada peça; créditos e licenças (APSL/BSD/GPL) ao lado;
  - 9 línguas, sem barra horizontal, padrão mac style.
- **Manual (J):** explicar a árvore de forma simples para o usuário comum.

## R. Loja de aplicativos unificada + Atualizações (pedido 17/12 08h18)
- Atualizar a loja unificada (Loja + Atualizações) com todas as novas compatibilidades, para downloads e atualizações:
  - pacotes FreeBSD (pkg, 64 e 32);
  - Canivete: Windows/Wine, Linux Debian/Ubuntu, Mac (.dmg/.app/.pkg, leitura);
  - peças do Crossfade: NetBSD/OpenBSD/Darwin (GCD, Bonjour etc.);
  - apps do pouOS (Directeur, Sinusoïdale, PixelLab e ferramentas pou-*);
  - temas e fundos dinâmicos (Cascata).
- Cada item mostra a origem/camada (selo « nativo », « Canivete · Windows » etc., coerente com a árvore de « Sobre este pouOS », item Q), ícone, prévia, descrição e versão.
- A instalação vai para a camada certa sozinha, com isolamento « engarrafado ».
- As atualizações do sistema e dos apps aparecem num só lugar e não sobrescrevem personalizações do pouOS (logo, Cascata, Breeze modificado), mantendo os hashes do pkg em ordem.
- Funcionar offline (catálogo/pacotes embutidos) e online, no Live com permanência e no instalado, em 64 e 32 bits, nas 9 línguas, no padrão mac style, sem barra horizontal.

## S. Menu global: menus dos apps na barra superior, como no Mac (pedido 17/12 08h25)
- Os menus de TODOS os aplicativos devem abrir no menu superior do sistema (Arquivo, Editar, Visualizar…), como no Macintosh, e não dentro da janela.
- **64 bits (Plasma):** applet « Menu global » (org.kde.plasma.appmenu) na barra superior, ao lado do piolho; plasma-integration/appmenu-gtk-module para apps GTK2/3; KDE/Qt nativos.
- **Firefox:** extensão ou barra de menus com `ui.key.menuAccessKeyFocuses`. Conferir que a integração KDE já existente continua funcionando.
- **Wine (Canivete):** menus na janela. Avaliar a ponte; senão registrar a limitação.
- **Apps pouOS (Python/Qt):** `setNativeMenuBar` / QMenuBar exportado via DBus (registrar o menu).
- **Directeur, PixelLab** (Qt): menus exportados.
- **Sinusoïdale** (ImGui/SDL): menu próprio desenhado na janela. Avaliar exportar o menu via DBus (dbusmenu) ou, se não for viável, registrar a limitação com honestidade.
- **32 bits (XFCE):** xfce4-appmenu-plugin (vala-panel-appmenu) + appmenu-gtk-module + registrar Qt5; mesmo comportamento.
- Mostrar o nome do app em negrito após o piolho, como no Mac. Os menus somem da janela quando exportados, sem duplicar.
- Se o app não exportar, o menu fica na janela; nunca sumir.
- Testar cada app instalado (64/32, Live/instalado), claro/escuro, 9 línguas, sem mudar o layout mac style.

## T. Fechar janela ≠ encerrar app, como no Mac (pedido 17/12 08h32)
- Padrão para TODOS os aplicativos: fechar a janela (botão vermelho / Ctrl+W) encerra só aquele documento ou projeto; o app continua aberto, ativo no Dock (indicador) e no menu global (item S), pronto para o próximo projeto.
- Encerrar o app: pelo menu superior (« Encerrar <App> » / Ctrl+Q) ou clique direito no ícone do Dock → « Encerrar ». Clicar no ícone do Dock com o app aberto e sem janela → abre nova janela ou o seletor de projetos.
- **Implementação:**
  - apps pouOS (Python/Qt) e os de Guilherme (Directeur, PixelLab, Sinusoïdale): `QApplication.setQuitOnLastWindowClosed(False)` + ação Encerrar + reabrir janela pela ativação (DBus/Dock);
  - Sinusoïdale: SDL — fechar a janela esconde/volta à tela de boas-vindas, Encerrar no menu;
  - apps de terceiros (Firefox, VLC, LibreOffice/WPS, KDE, GTK) sem esse suporte: avaliar um serviço pouOS (« pou-persistance-app ») que mantém o processo em segundo plano quando possível (ex.: opções do próprio app; Firefox `browser.quitShortcut`/manter em segundo plano; KDE « manter na bandeja ») e o Dock mostra o app ativo;
  - Wine (Canivete): ver o possível.
- O Dock (Plasma Latte/Task Manager no 64; Plank no 32) mostra o ponto de app aberto mesmo sem janela, e o clique direito tem « Encerrar » (também « Forçar encerramento »).
- Liberação de memória: app sem janela ocioso é tratado pelo Governador e pelo Flacon com prioridade baixa (« engarrafado », item M), para não pesar.
- Testar app por app, 64/32, Live/instalado, 9 línguas. Registrar com honestidade os apps onde não for possível.

## U. Wi-Fi funciona no Live mas NÃO no instalado (relato 17/12 11h24)
- Dell N4050, Atheros AR9287 (ath / if_ath; wifibox0 previsto). Mesma família de causas do item C (o que o Live faz e o instalado não).
- Comparar Live × instalado:
  - `rc.conf`/`rc.conf.d` copiados de `/conf/base/etc` (o Live monta /etc daí): `wlans_ath0`, `ifconfig_wlan0="WPA DHCP"`, `create_args_wlan0` (país/regdomain);
  - `wpa_supplicant.conf` e redes salvas (permissões 0600);
  - `pou-detect` e `/var/db/pou/profil` excluídos da cópia (`--exclude ./var/db/pou`) → pou-reseau/pou-antenne sem perfil;
  - módulos e firmware no `loader.conf` do instalado (if_ath, ath_hal, wlan_*; `pou_kld32` no 32);
  - devd (pou-hotplug), `pou-reseau` e `pou-wifi` ativos no instalado;
  - wifibox (se usado) e bhyve/vmm no instalado;
  - Bluetooth/coexistência;
  - resolv.conf/local_unbound, DHCP (dhclient);
  - NetworkManager × pou-reseau, sem conflito;
  - regdomain e país;
  - arquivos não copiados pelo tar (item 1, acentos).
- Correção: o instalador grava a configuração de rede funcional do Live (redes salvas e senhas no chaveiro, perfil de hardware, módulos) no instalado; `pou-detect` roda no 1º boot do instalado. Reconectar sozinho no boot e após suspender (item F).
- Testar: VM com Wi-Fi emulado (se possível) e o roteiro no Dell. 64 e 32 bits, BIOS e UEFI.
- Ordem: passo 6 (lentidão do instalado / diferenças Live × instalado), junto do diagnóstico comum.

## SEQUÊNCIA LÓGICA DE IMPLEMENTAÇÃO — próxima sessão (substitui as listas anteriores)
Base: ISO de 16/12 (sha256 4b3cca29…).
Regras: não remover nada; padrão pouOS (mac style); 64 e 32 bits; Live e instalado; 9 línguas; entrega completa em partes ≤ 190 MB + juntador.

1. **Instalador que funciona** (item 1): falso « A instalação falhou »; cópia em UTF-8 (arquivos com acento); status real da cópia.
2. **Boot do instalado** (B): o instalado inicia sozinho; a mídia lista e inicia o instalado (BIOS/UEFI, disco interno/USB/cartão, 64/32).
3. **Menu de boot** (A): itens 10–12 com tecla (máx. 9 números + letras).
4. **Autodetecção e auto-organização do boot e da inicialização** (L, parte boot): base para os passos seguintes.
5. **Mouse USB e Bluetooth em todos os modos de boot** (G).
6. **Lentidão do instalado** (C) **+ Wi-Fi que não funciona no instalado** (U): diagnóstico (driver de vídeo, perfil /var/db/pou, caches, sysctl/loader) e correção.
7. **Isolamento "engarrafado" de apps e recursos + travamento do Sinusoïdale no instalado** (M)
7b. **Governador, Flacon, Eau, Crossfade e Canivete** (D): integrados e mais autônomos; buffers grandes e rápidos; pré-carregamento; interface levíssima sem glitch; áudio/vídeo lossless primeiro.
8. **Abertura de menus, janelas e apps** (L, parte sessão): pré-carregamento aprendido; janelas lembradas.
8b. **Padrões do menu superior e do Dock** (N) + **menu global dos apps na barra superior** (S) + **fechar janela mantém o app aberto, Encerrar pelo menu/Dock** (T).
8c. **Ícone oficial do pouOS em todo o sistema** (O).
9. **Volume e brilho persistentes** (E).
10. **Suspensão e volta** (F): tela → login → recursos → ambiente.
11. **Aprendizado e sessão** (H): tema da sessão anterior; perguntar se reabre a sessão; salvar as configurações que funcionam.
12. **Integração das contas** (K) com apps e sistema.
12b. **Família Darwin aproveitada: Canivete-Mac, formatos Apple** (P) **+ misturas Darwin no Crossfade/Canivete, integração entre as tecnologias e árvore de sistemas em « Sobre este pouOS » e janelas** (Q). Fazer DEPOIS do passo 8 (Governador/Flacon/Eau) e do isolamento, para que as marcações reflitam o que foi testado.
12c. **Loja unificada + Atualizações com todas as novas compatibilidades** (R), logo depois de 12b.
13. **Traduções** (I e I-bis): todo o sistema, apps e o instalador.
14. **Manual e suporte ao usuário** (J): por último, para documentar o que ficou pronto.
15. **Testes na VM**: Live e instalado, 64 e 32 bits, BIOS e UEFI; medições antes e depois.
16. **Entrega completa e organizada**, em ordem numérica, com o relatório curto e honesto.

## Decisão 25/12 — sem troca de kernel
- Conversa de 25/12 sobre usar o kernel do PureDarwin (XNU): decidido MANTER o kernel FreeBSD (15.1/14.5). Todas as anotações acima continuam valendo, sem essa mudança.
- Motivos registrados:
  - o PureDarwin 2026.12 usa a camada fbsdkpi (drivers FreeBSD e drm-kmod via LinuxKPI), mas os programas são Mach-O: os pacotes FreeBSD do pouOS não rodariam;
  - não há edição de 32 bits;
  - a versão é recente e pouco testada.
- Também conversado em 25/12, sem decisão: remover os instaladores e gerar uma imagem RAW .img permanente. HFS+ com gravação como raiz não é viável no kernel FreeBSD; a alternativa proposta foi UFS2/ZFS + partição de troca HFS+/exFAT. Aguardando respostas dele (edições juntas ou separadas, tamanho do disco, exFAT).

## V. Plano GitHub (decidido 25/12, para quando houver cota)
- Fazer no repositório `dbtechnologia/PouOS` com GitHub Actions:
  - enviar a ISO de 16/12 (partes) para uma Release;
  - roteiro de construção numa VM FreeBSD na máquina do Actions monta a imagem `.img` permanente (UFS2, sem instaladores, item « RAW img »);
  - publica o resultado na Release.
- Divisão de arquivos: NÃO usar mais as TAR de 190 MB. Usar o limite do GitHub (assets de Release até 2 GiB cada): dividir em pedaços < 2 GiB, de preferência ~1,9 GiB.
- Junção o mais fácil possível, em qualquer Mac, Windows ou Linux e nas ferramentas do GitHub:
  - pedaços binários simples (`pouos-1.0.img.001`, `.002` …), sem compressão especial ou com `.xz` opcional;
  - Mac/Linux: `cat pouos-1.0.img.* > pouos-1.0.img`;
  - Windows: `copy /b pouos-1.0.img.001+pouos-1.0.img.002+… pouos-1.0.img` (ou um `juntar.bat` de um clique), e também abre no 7-Zip;
  - arquivo `SHA256SUMS` para conferir; LEIA-ME curto nas 9 línguas;
  - opcional: `gh release download` baixa tudo de uma vez.
- Manter compatível com o Mac Mojave (sem ferramentas novas).

## W. Plano técnico pesquisado (25/12) — pouOS 1.0 em imagem RAW .img permanente, sem instaladores, pelo GitHub
**Princípio:** NÃO mudar o funcionamento do Live (está perfeito). A imagem é o MESMO sistema do Live (mesmos arquivos, o mesmo /etc que o Live usa e os mesmos serviços), só que gravado num disco UFS2 gravável em vez de ISO + camadas. Assim evitamos os problemas do « instalado » (lentidão, Wi-Fi).

### 1. Subir a ISO de 16/12 para o GitHub (daqui)
- Repositório `dbtechnologia/PouOS` (acesso com push via add_repo).
- Release `iso-1612`: a ISO lida direto do disco daqui e enviada em pedaços de 1 GiB (`pouos-1.0-universal.iso.001…022`), sem ocupar espaço: gerar um pedaço, enviar, apagar.
- Limite do GitHub: cada arquivo < 2 GiB; até 1000 por Release; sem limite de tamanho total.

### 2. Montagem no GitHub Actions (runner Ubuntu)
- Liberar espaço no runner (padrão ~14 GB livres; scripts de limpeza chegam a ~50 GB). Necessário: ISO 22 GB + disco-alvo ~22 GB; depois apagar a ISO antes de comprimir.
- Ferramenta: QEMU com KVM no runner Linux, rodando O PRÓPRIO Live do pouOS (já tem gpart, newfs, gptboot, loader.efi, tar) com um 2º disco virtual de destino. É o mesmo método usado na VM daqui (qlive), sem baixar outra imagem FreeBSD. Alternativa: vmactions/freebsd-vm com makefs + mkimg.
- Repositório público = minutos de Actions ilimitados; privado tem cota mensal. Job ≤ 6 h.

### 3. O que o roteiro faz dentro da VM (64 e 32 bits)
- Particionar o disco-alvo em GPT:
  - `efi` (ESP com loader.efi e o tema rEFInd do pouOS);
  - `freebsd-boot` (gptboot) + pmbr (BIOS antiga);
  - `pouOS` (64, UFS2, SU+J, rótulo `gpt/pouos`);
  - `pouOS_Legere` (32, UFS2, rótulo `gpt/pouos-legere`).
  - O menu de boot pouOS continua escolhendo 64/32 (o mesmo menu, só sem os itens de instalação).
- Copiar cada edição com `tar -cpf - | tar -xpf -` (com `LC_ALL=C.UTF-8`, por causa dos acentos — erro visto no instalador em 16/12).
- /etc = o /etc REAL do Live (`/conf/base/etc` + o que o rc do Live aplica). Conferir com `diff` contra um Live em execução.
- fstab com root UFS rw por rótulo; `growfs_enable=YES` (cresce para o disco inteiro no primeiro boot); swap/arquivo pelo Flacon.
- Desligar só o que é exclusivo do Live (pou_reroot/reboot -r, montagem ISO + unionfs, criação da partição de permanência); manter pou-detect (perfil no 1º boot), pou_precharge, Governador, Flacon, Eau, Crossfade, Canivete e todo o resto igual.
- Remover os instaladores:
  - itens « Installer » dos menus BIOS (local.lua) e UEFI (rEFInd);
  - páginas de instalação do `pouos-assistant`;
  - `pou-install`, o utilitário de disco do instalador e os lançadores (.desktop).
  - Guardar cópia em `/usr/local/share/pou/retirados/` (regra de não perder nada).
- Ícone/nome do disco « pouOS ».

### 4. Saída
- Imagem RAW `pouos-1.0.img` comprimida em `.img.xz` (o balenaEtcher grava .img.xz direto; Rufus/dd gravam .img), dividida em pedaços < 2 GiB:
  - `pouos-1.0.img.xz.001`, `.002` …;
  - `SHA256SUMS`;
  - `juntar.command` (Mac), `juntar.sh` (Linux), `juntar.bat` (Windows);
  - LEIA-ME nas 9 línguas.
- Juntar:
  - Mac/Linux: `cat pouos-1.0.img.xz.0* > pouos-1.0.img.xz`;
  - Windows: `copy /b pouos-1.0.img.xz.001+pouos-1.0.img.xz.002+… pouos-1.0.img.xz` (ou o 7-Zip abre o .001);
  - GitHub: `gh release download`.
- Gravar com balenaEtcher (qualquer sistema) ou Rufus no modo DD.

### 5. Testes antes de entregar (no próprio runner)
- Boot BIOS e UEFI das duas edições em QEMU até o desktop.
- Gravar arquivo, reiniciar e conferir que permaneceu; desligamento brusco + reboot (SU+J).
- Conferir que nenhum item de instalação aparece e que Wi-Fi/perfil/precharge funcionam como no Live.

### Riscos registrados
- Espaço do runner apertado; KVM no runner Linux é suportado mas o GitHub não garante VM aninhada.
- Na primeira execução sempre surgem erros: prever 2–3 rodadas.
- HFS+ gravável como raiz não é possível no kernel FreeBSD (decisão de 25/12: sistema em UFS2).

## Repositório (25/12)
- Código-fonte da entrega de 16/12 migrado para https://github.com/dbtechnologia/PouOS (público), branch main, commit 7e79e96. Base para o plano W (imagem .img pelo GitHub Actions).

## Juntadores num só zip (pedido 27/12 17h52)
- Enviar TODOS os comandos de juntar junto com o LEIA-ME do juntar num único arquivo zip chamado **"Una as partes.zip"**.
- Dentro dele, um comando por sistema com o título:
  - **"Una as partes no Mac.command"** (permissão de execução preservada no zip; inclusive Mojave);
  - **"Una as partes no Linux.sh"**;
  - **"Una as partes no Windows.bat"**;
  - e assim por diante para outros sistemas, se houver (ex.: FreeBSD/pouOS).
- Mais o LEIA-ME do juntar no mesmo zip. Substitui os juntar.* soltos e o juntar-mac.zip na Release (workflow imagem.yml, etapa "Compactar e dividir").
- Lembrar: links diretos de download e o comando de Terminal (curl) para quem não consegue clicar nos ícones da Release (Safari antigo do Mojave).
