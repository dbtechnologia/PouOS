# Directeur — editor de vídeo do pouOS

Directeur é o editor de vídeo não linear do pouOS. Também roda no Debian e no Ubuntu,
em i386 e x86_64. Usa Python 3 e Qt 6 (ou Qt 5), e todo o trabalho com mídia passa pelo FFmpeg.

## Recursos

- **Linha do tempo**: V1 magnética, trilhas de sobreposição V2…V16 e de áudio A1…A16, títulos na trilha T. Cada trilha
  pode ficar muda, em solo ou travada, e ter altura própria. O zoom do tempo e o das trilhas usam barras de rolagem
  com zoom (arraste as pontas), deslizantes, Ctrl+roda e Alt+roda.
- **Edição**: cortar, aparar, mover, duplicar, seleção múltipla, ímã, marcadores, intervalo I/O, desfazer ilimitado,
  congelar quadro, velocidade 0,25×–4×, de trás para frente, separar e extrair áudio (WAV, FLAC, MP3, AAC).
  Menus de contexto em clipes, transições, trilhas e áreas vazias.
- **Importação ampla**: vídeo de celular gravado em pé (rotação), entrelaçado (vira progressivo), HDR PQ/HLG
  (convertido para SDR), pixel anamórfico, GIF e WebP animados, SVG, HEIC, sequências de imagens numeradas e
  arquivos com várias faixas de áudio. Dá para importar uma pasta inteira e reconectar mídias que mudaram de lugar.
  Fontes que o player não toca direto ganham uma cópia normalizada para a prévia, sozinhas.
- **Formatos de tela**: horizontal, cinema, clássico, vertical (9:16, 4:5, 3:4, 2:3), quadrado ou personalizado.
  O botão Girar troca horizontal por vertical. Cada clipe pode encaixar, preencher, esticar ou usar fundo desfocado.
  Ao importar o primeiro vídeo em pé, o Directeur oferece mudar a tela. Há guias de áreas seguras, terços, centro e
  das zonas cobertas pela interface dos apps de vídeo vertical.
- **Transições**: 65 tipos, 17 delas criativas (persianas, xadrez, relógio, espiral, coração, íris suave…), como
  objetos na linha do tempo. Clique para selecionar, arraste as bordas para mudar a duração e use o botão direito
  para trocar o tipo. Há um navegador com miniaturas e um botão "+" sobre cada corte.
- **Efeitos**: 80 de vídeo e 60 de áudio próprios, mais os plugins livres instalados (frei0r, LADSPA, LV2), numa
  pilha por clipe com ordem, liga/desliga e parâmetros. Entre eles: looks prontos, níveis, exposição, manter uma
  cor, duotone, glow, tilt-shift, neon, desenho animado, câmera térmica, glitch, caleidoscópio, câmera tremida, zoom
  no ritmo, vídeo 360° para plano, correção de perspectiva e de grande-angular, stop-motion; no áudio, equalizador
  paramétrico e de 18 bandas, nivelador, multibanda, de-clique, de-clip, remoção de zumbido, voz de podcast,
  karaokê, bitcrusher, auto-pan. Os plugins são testados automaticamente, e os incompatíveis ficam ocultos.
- **Cor e imagem**: brilho, contraste, saturação, gama, rodas de cor, temperatura, matiz, LUT .cube e escopos
  (forma de onda, parada RGB, vetorscópio, histograma).
- **Composição**: keyframes de posição e escala com interpolação suave, keyframes de volume, chroma key e máscaras.
  Câmera lenta com repetição de quadros, mistura suave ou interpolação de movimento.
- **Títulos e legendas**: modelos, animações (subir, entrar pelos lados, créditos rolando), SRT (importar e
  exportar) e legendas automáticas da fala com whisper.cpp, offline.
- **Áudio**: mixer com ganho, pan, mudo, solo e medidores por trilha e saída geral; medição de loudness EBU R128 da
  mixagem e de cada clipe (com nivelamento automático); alvo de loudness na exportação (−14, −16, −23, −24 LUFS);
  canais (mono, só esquerdo, só direito, inverter) e faixa de áudio por clipe; amostragem do projeto em 44,1, 48 ou
  96 kHz.
- **Reprodução**: J/K/L com 1×, 2×, 4× e 8× nos dois sentidos, repetir, tocar o intervalo I→O e ao redor da agulha,
  volume e mudo da prévia, código de tempo digitável (01:02:03:04, 10204, +2s, −15), rolagem da linha do tempo por
  página, contínua ou parada, e visualizador em tela cheia.
- **Prévia fiel**: renderização em trechos, em segundo plano, com o mesmo motor da exportação.
- **Exportação**, em segundo plano e com fila:
  - vídeo: H.264, H.265, AV1, VP9, ProRes (Proxy a 4444), DNxHR (LB a 444), FFV1, Ut Video, MPEG-2, MPEG-4,
    Motion JPEG, Theora e WMV, em MP4, MOV, MKV, WebM, MXF, AVI, MPG, TS, OGV ou WMV;
  - GPU: NVENC, Quick Sync e VAAPI, que só aparecem depois de um teste real na máquina;
  - animação: GIF, APNG e WebP;
  - áudio: MP3, AAC, Opus, Vorbis, FLAC, WAV (16, 24 ou 32 bits), AIFF, ALAC, AC-3 e WMA, ou um arquivo por
    trilha (stems);
  - imagem: PNG, JPEG, WebP, TIFF, AVIF, JPEG XL, BMP, QOI, DPX e EXR; também sequência de imagens e folha de
    contato.

  Há predefinições para YouTube, Reels, TikTok, Shorts, Instagram, WhatsApp, master ProRes, Avid, arquivo sem perdas,
  DVD, GIF, podcast e estúdio. Exportar em outro formato de tela reenquadra o projeto, por exemplo com fundo
  desfocado.
- **Assistentes**: detectar cenas, remover silêncios, legendas automáticas e conexão com assistentes do sistema
  (veja `docs/assistentes.md`).
- **Interface responsiva de 144p a 4K**, guiada por um sistema de design único (veja `docs/sistema-de-design.md`).
  Tem layouts prontos (Edição, Cor, Áudio, Legendagem), tamanho da interface de 75 % a 200 %, temas claro e escuro.
- **Atualizações pelo sistema**: os metadados AppStream fazem o Directeur aparecer na Boutique do pouOS, no Discover e
  no GNOME Software. A janela Ajuda → Componentes e atualizações mostra os componentes e abre a central de
  atualizações.

## Instalação

- **pouOS / FreeBSD**: `sudo sh install.sh`, ou o port em `packaging/freebsd/multimedia/directeur`.
- **Debian / Ubuntu**: `sudo apt install ./directeur_0.6.0_all.deb` (substitui os pacotes antigos `ciseaux` e `tesoura`), ou
  `sudo sh install.sh`.
- **Sem instalar**: `make run`.

Projetos de versões anteriores (`.ciseaux` e `.tesoura`) abrem normalmente.

## Testes

`make test` gera mídia sintética e exercita edição, efeitos, plugins, trechos da prévia e exportação.
`tests/test_v06.py` testa também:

- importação de mídias difíceis;
- tela vertical com todos os enquadramentos;
- cada efeito e cada transição do catálogo;
- cada formato de exportação disponível.
