# Rodada de 16/12/2026 — pouOS 1.0: lentidão do Sinusoïdale, Live que não volta após travar, telas pouOS, tema Cascata

Pedido (16/12 09h30, fotos do Dell com o Sinusoïdale vazio e depois aberto). Ele pediu:
- corrigir a lentidão extrema do Sinusoïdale ao iniciar e o travamento do Live, que depois não inicia de novo;
- substituir por telas pouOS todas as telas com logo KDE/FreeBSD: boot, desligar, reiniciar, trocar usuário, logoff;
- usar "pouOS 1.0" em todas as menções;
- organizar a leitura e a gravação e atualizar os índices;
- tornar o papel de parede Cascata dinâmico, criar mais temas dinâmicos com ele e fazer do Cascata o tema padrão oficial.

Depois acrescentou:
- 09h33: entregar a versão definitiva, sem remover nada;
- 09h48: otimizar também o Directeur e o PixelLab;
- 10h22: o Live sempre tem dificuldade de iniciar pela segunda vez depois de qualquer lentidão; isso não pode acontecer;
- 10h32: atualizar os instaladores;
- 11h32: o tema padrão é o Cascata.

## Causas medidas e correções (64 e 32 bits)

### Sinusoïdale
- **Causa:** o laço de desenho redesenhava sem parar. Sem sincronia vertical (por exemplo, com renderização por software) consumia todos os núcleos.
- **Medição (binário Linux nativo, Xvfb, 10 s parado):** 184 % de CPU antes, 18 % depois.
- **Correção no main.cpp:**
  - até 60 quadros/s com interação ou com o transporte tocando (30 com llvmpipe);
  - parado, espera eventos e redesenha 4 a 8 vezes/s;
  - teto de quadros também sem vsync;
  - a primeira imagem é pintada antes do `App::init` (a janela não fica mais vazia mostrando o papel de parede).
- Recompilado amd64 e i386; os sysroots foram refeitos em `sysr/sr-*`.

### Directeur
- **Causa:** a cada sessão Live nova, sem cache, rodava o FFmpeg 231 vezes (validação de 101 plugins frei0r e miniaturas de efeitos).
- **Correção:** caches de sistema em `/usr/local/share/directeur/cache-sistema`, gerados na VM para cada edição:
  - `ffmpeg.json`, com chave de tamanho e data do executável;
  - `plugins-frei0r.json` e `plugins-validos-2.json`;
  - 246 miniaturas em `fx-thumbs`.
- Arquivos alterados: `media.py`, `plugins.py` e `ui/browser.py`, com os `.pyc` em hash sem verificação.
- **VM:** de 231 para 4 execuções do FFmpeg.

### PixelLab
- **Causa:** o lançador abria um Python extra só para testar PyQt5/numpy/PIL a cada início.
- **Correção:** escolha por teste de pastas (`python3.12`). A busca antiga continua como reserva.

### Live que não volta depois de travar (`pou-persistance`)
- **Causa 1:** `sync_etc` copiava `master.passwd`/`group` com `cp` a cada 45 s. Um corte no meio deixava o arquivo vazio, e a fusão em awk com arquivo vazio gerava um `master.passwd` só com o usuário `pou`: sem root e sem contas de serviço, o boot seguinte trava. Reproduzido em teste.
- **Correção da causa 1:**
  - cópia atômica (temporário + mv) e só quando muda, com cópia `.precedent`;
  - validação na restauração (root/wheel e número de campos), usando a cópia anterior se o arquivo estiver abîmé.
- **Causa 2:** `fsck -p` sem recurso. Correção: `fsck -y` se o `-p` falhar e nova tentativa de montagem. Ativa SU+J (journal das soft updates) na partição: depois de reset, a reposição leva segundos.
- **Causa 3, achada na VM:** o montador automático do Live (`/media/da0p4`) pegava a partição recém-criada, e o montar em /persist dava "Device busy". Correção: `liberer_persist` desmonta antes.
- **VM:**
  - criação da partição, boot 2 com permanência e reset forçado → boot 3 OK com journal SU+J;
  - `master.passwd`/`group` vazios + sync + reset → boot 4 OK: o log diz « abîmé … ignoré », as contas ficaram intactas e a cópia foi refeita pela sync.

### Telas pouOS
- **Kernel (vt, splash interno do FreeBSD):** logo trocado no lugar (`vt_logo_image` 257×219, "pouOS 1.0") no amd64, no i386 e no `/boot/lua/kernel386`, que é o mesmo extent.
- **Imagens do carregador:** `pouos-splash`, `pouos-arret` e `pouos-marque` com "pouOS 1.0". As `freebsd-*.png` de reserva foram trocadas pela marca pouOS. O ASCII do carregador ganhou "1.0" e o título do menu é "pouOS 1.0".
- **Menu UEFI (rEFInd):** os 9 `fond.png` dentro do `efiboot.img` foram alterados no lugar; o extent é o mesmo da partição GPT 2 e do El Torito. Também os `fond.png` do instalador em `share/pou/efi/icons`.
- **Plasma:**
  - a tela de sair, desligar e reiniciar (Breeze `Logout.qml`) ganhou a marca "pouOS 1.0" (vista na VM);
  - o splash Breeze de reserva passou a ser o splash pouOS;
  - "Sobre" do KDE (`kcm-about-distrorc`) agora mostra pouOS 1.0 com o logo pouOS em vez de FreeBSD;
  - o SDDM breeze de reserva usa o logo pouOS.
- **SDDM pouos:** fundo Cascata.
- **32 bits (LightDM GTK):** fundo Cascata e logo pouOS na tela de login e de troca de usuário.

### pouOS 1.0
- `pou-release` com VERSION=1.0.
- `build-id` pouOS-1.0-amd64-20261216a. Ao trocar o build-id, a permanência antiga separa as camadas antigas.
- `pou-apropos` (título "pouOS 1.0").
- `pouos-assistant`: "Bem-vindo ao pouOS 1.0" e título da janela.
- `motd` (/etc e /conf/base/etc), manual, metadados do LnF e do SDDM.
- Partes e juntador renomeados para `pouos-1.0-universal`.
- Não alterado: `/etc/os-release` (gerado pelo FreeBSD) e os nomes dos itens do menu de boot (largura da caixa).

### Tema Cascata (padrão oficial)
- **Origem:** fundo "Next" do KDE (Krystian Zajdel, CC-BY-SA-4.0), que em pt_BR se chama "Cascata".
- **4 temas dinâmicos** (aurora, dia, crepúsculo, noite): Cascade, Cascade-Brume, Cascade-Aurore e Cascade-Minuit. Ficam em `share/pou/fonds-dynamiques` nas 2 edições e como pacotes `wallpapers/pouOS-Dynamique-Cascade*` no 64, com `images_dark`.
- **pou-apparence:** padrão Dynamique=Cascade, traduções, Cascata no topo. No 32 bits lista os dinâmicos direto da pasta.
- `plasma-disposition.js` (primeiro login) usa o Cascade.
- **VM:** o primeiro boot abre com o Cascata.

### Índices
- Bancos do pkg: hashes atualizados no lugar (4 cópias).
- `precharge-demarrage.list` e `bootcache.list` reordenados pela ordem física na ISO.

## Diário
- `pouiso/isoedit-journal-1216.bin` (desfazer com `annuler`).
- Ferramentas da rodada em `/home/claude/w16`.

## Não testado
- Hardware real.
- Live 32 bits no boot da VM: só chroot e sintaxe.
- Instalação completa até o fim, por falta de espaço em disco.

## Entrega 16/12 (sha256 ISO 4b3cca291d9e850b5bff81aba347d29a6b8e0ddfbad53dfe1171d17ae59706c3, 22116581888 bytes)
- 68 partes renomeadas para pouos-1.0-universal.partNN.tar.xz (todas regeradas).
- 7 lotes; o último inclui o juntador e o SHA-256.
- Manifesto em envio/manifeste-1612.txt e juntador em envio/juntar1612 (modelos em juntar/modeles-1.0).
- LEIA-ME passo 0: apagar as partes 0.1 e gravar com o Rufus em modo DD.
- Arquivo interno continua pouiso/pouos-0.1-universal.iso; o juntador gera pouos-1.0-universal.iso.
