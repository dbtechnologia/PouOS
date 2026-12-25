# PixelLab 2.0

**Editor de imagens, revelador de fotos, quadro infinito e criador de imagens: tudo em um só aplicativo.**

O PixelLab reúne os recursos de cinco aplicativos criativos da Apple (Pixelmator Pro,
Photomator, Photomator Pro, Freeform e Image Playground) numa interface única, em português,
pensada para o usuário comum. Roda no **Debian**, no **Ubuntu**, no **FreeBSD** e no **pouOS**,
em **i386 (32 bits)** e **x86_64 (64 bits)**, com processadores Intel e AMD. O código não depende
de arquitetura, então também roda em ARM e RISC-V onde houver PyQt5.

Toda a IA roda **no seu computador, sem internet**. A internet serve só para baixar modelos,
se você preferir isso a instalar o pacote `pixellab-ia`.

---

## O que mudou na 2.0

| Área | Novidade |
|---|---|
| Interface | Painéis e abas redimensionáveis: arraste a linha divisória; duplo clique recolhe o painel. Abas se adaptam ao espaço (ícone + texto → só texto → só ícone). Barras de ferramentas quebram linha em janelas estreitas. O tamanho de cada painel é lembrado. |
| Aceleração gráfica | Desenho da tela por OpenGL quando há GPU de verdade (Intel, AMD, NVIDIA; 32 e 64 bits). Renderizadores por software (llvmpipe) são detectados e evitados. OpenCL acelera o processamento quando disponível. Ajuste em Preferências ▸ Desempenho. |
| Desempenho automático | O PixelLab mede processador, memória, GPU e sistema e escolhe um perfil (econômico, equilibrado, máximo): tamanho da prévia, blocos de processamento, threads, modelo de recorte e limite de pixels (40 MP em 32 bits). |
| Remover fundo | Modelo IS-Net com refino de borda por filtro guiado (cabelo, pelo) e remoção do halo de cor do fundo antigo. Diálogo com precisão, detalhe da borda, ajuste da borda e suavização. |
| Remover objetos | LaMa, o mesmo tipo de modelo usado por ferramentas profissionais, com reserva clássica (shift-map e Telea) quando o modelo não está instalado. Cada região é preenchida separadamente, no tamanho certo. |
| Remover textos e logomarcas | Novo. Detecta textos (PP-OCRv3) e logomarcas (símbolos ao lado do texto, selos em fundo liso, cantos), mostra a seleção para revisar e preenche o espaço de acordo com o tipo de imagem (foto, gráfico, documento). |
| Super resolução | Real-ESRGAN 4× em blocos (para imagens grandes e computadores com pouca memória). |
| Redução de ruído | Estima o ruído da foto e combina médias não locais, filtro guiado e suavização na proporção certa para cada nível de ruído. |
| Aprimorar | Coeficientes calibrados em fotos de licença livre (veja os resultados abaixo). |
| Efeitos | 30 efeitos refeitos, com prévia ao vivo, parâmetros e opção de criar nova camada: aquarela, óleo, esboço colorido, desenho animado, retícula, desfoque de lente, granulação de filme, vinheta, bulge, ondas e outros. |
| Máscaras de camada | Adicionar, editar com pincel e borracha, inverter, aplicar, transformar em seleção. Salvas no projeto. |
| Vetorização | Novo. Fotos, desenhos e resultados viram SVG (cores, pôster ou preto e branco), com curvas suavizadas e sem frestas entre as formas. Disponível no Editor, Fotos, Quadro, Criar e na linha de comando. |
| Assistente | Peça em português: "aumente o contraste, remova o fundo e aplique a vinheta". Funciona offline (regras próprias) e, se houver, usa a IA de linguagem do sistema (Ollama, llama.cpp, LocalAI, LM Studio, Jan). Ctrl+K. |
| IA do sistema | Serviço local `pixellab --servico` (127.0.0.1:7433, com token) que oferece as ferramentas do PixelLab, no formato de chamada de funções, para a IA do pouOS ou para qualquer agente local. |
| Integração | Ações no menu do gerenciador de arquivos (Nautilus, Caja, Nemo, Dolphin, Thunar), miniaturas de `.plab`, `.plboard`, `.ora` e `.kra`, linha de comando completa. |
| Arquivos | Formatos com camadas (PSD e OpenRaster), HEIC, AVIF, RAW, 16 bits, HDR, SVG e PDF. Detalhes abaixo. |

## Formatos de arquivo

| | Abre | Salva |
|---|---|---|
| Comuns | PNG, JPEG, WebP, TIFF, BMP, GIF (1º quadro), ICO, TGA, PPM/PGM | PNG, JPEG progressivo, WebP (com ou sem perdas), TIFF (LZW), BMP, GIF, ICO (16 a 256 px), TGA, PPM |
| Com camadas | **Photoshop PSD/PSB** (camadas, nomes Unicode, opacidade, modos de mesclagem, visibilidade, máscara de camada; RGB 8 e 16 bits, compressão RLE e ZIP), **OpenRaster .ora** (GIMP, Krita, MyPaint), Krita .kra (imagem combinada) | **PSD** e **OpenRaster** com camadas |
| Alta faixa tonal | PNG e TIFF 16 bits, OpenEXR e Radiance HDR (com ajuste de tom) | PNG e TIFF 16 bits |
| Câmeras e celulares | RAW (CR2, CR3, NEF, ARW, DNG, ORF, RW2, RAF, PEF, SRW e outros) com rawpy ou dcraw, ou a prévia em tamanho real que o próprio RAW traz; HEIC/HEIF e AVIF com pillow-heif ou libheif | AVIF e HEIC (com pillow-heif) |
| Outros | SVG, PDF (1ª página, 300 dpi), JPEG 2000 | SVG (vetorizado), PDF, JPEG 2000 |

- **Cor correta:** perfis ICC embutidos (Adobe RGB, Display P3, ProPhoto…) são convertidos para sRGB na abertura, e o sRGB é embutido em tudo que é exportado.
- **Metadados:** o EXIF da foto (câmera, data, GPS) é mantido na exportação. Dá para desligar no diálogo Exportar.
- **Orientação:** fotos de celular abrem na orientação certa.
- **CMYK:** JPEG e TIFF em CMYK são convertidos ao abrir.
- Pela linha de comando: `pixellab --cli formatos` mostra o que este computador abre e salva.

## Os quatro modos

| Modo | Inspirado em | O que faz |
|---|---|---|
| **Editor** | Pixelmator Pro | Camadas com máscaras, pintura, seleções, formas, texto, 30 efeitos, IA (remover fundo, objetos, textos e logos, super resolução, vetorizar) |
| **Fotos** | Photomator / Photomator Pro | Biblioteca de pastas, revelação não destrutiva, looks, recorte, sincronizar ajustes, exportação em lote |
| **Quadro** | Freeform | Tela infinita com notas, formas, imagens, conectores, desenho livre; exporta PNG, PDF e SVG |
| **Criar** | Image Playground | Gera imagens a partir de texto. Motor local, Stable Diffusion próprio ou servidor compatível com OpenAI. A IA do sistema pode enriquecer a descrição. |

Os modos se conversam: uma foto revelada abre no Editor, uma criação vai para o Quadro, um
quadro vira imagem no Editor, e assim por diante.

## Modelos de IA (pacote `pixellab-ia`, offline)

| Tarefa | Modelo | Licença | Sem o modelo |
|---|---|---|---|
| Remover fundo, selecionar objeto | IS-Net (alta precisão) e U²-Net-p (leve) | Apache-2.0 | heurística + GrabCut |
| Remover objetos | LaMa | Apache-2.0 | shift-map e Telea (OpenCV) |
| Super resolução 4× | Real-ESRGAN | BSD-3-Clause | ampliação com realce de bordas |
| Detectar textos | PP-OCRv3 (detecção) | Apache-2.0 | ferramenta indisponível |

Os modelos rodam com **ONNX Runtime** (mais rápido; obrigatório para o LaMa) ou com o
**OpenCV DNN** (já instalado como dependência). Instalação:

```sh
sudo apt install ./pixellab-ia_2.0.0_all.deb        # Debian/Ubuntu
pixellab --cli importar-modelos pixellab-ia_2.0.0_all.deb   # FreeBSD, pouOS ou qualquer sistema (sem root)
pixellab --cli baixar-modelos                        # ou baixar pela internet (verificação sha256)
```

## Comparação com resultados prontos

Medido neste computador (Ubuntu 24.04, x86_64, 2 núcleos, sem GPU) com fotos de licença livre
(CC0 e domínio público) de pessoas, bichos, objetos, comida e ambientes. Os números completos
e o método estão em [docs/benchmark.md](docs/benchmark.md); o teste pode ser repetido com
`tests/benchmark.py`.

| Ferramenta | PixelLab | Referência |
|---|---|---|
| Remover fundo (IoU, maior é melhor) | 0,896 em 1,5 s | rembg com o mesmo modelo IS-Net: 0,903 em 2,6 s · GrabCut: 0,371 |
| Detectar textos e logos (cobertura / falso positivo) | 94,4% / 1,6% | OpenCV MSER: 80,4% / 19,4% |
| Aprimorar automático (ΔE até o original, menor é melhor) | 9,32 | Pillow autocontraste: 10,60 · CLAHE: 14,83 · sem correção: 16,59 |
| Reduzir ruído (PSNR, σ=10 / 20 / 35) | 31,2 / 27,9 / 25,9 dB | desfoque gaussiano: 28,9 / 27,5 / 25,3 dB |
| Preencher área de texto removido (PSNR) | LaMa: 22,0 dB · difusão: 21,3 dB | OpenCV Telea: 19,7 dB |
| Super resolução 4× (nitidez em relação ao original) | 0,212 | bicúbica: 0,024 |
| Formatos sem perdas (PNG, TIFF, PSD, ORA, BMP, TGA, PPM, ICO) | ida e volta idêntica | PSD conferido com o leitor independente psd-tools |

Leia com honestidade:
- No recorte, o PixelLab empata com o rembg em qualidade e é cerca de 1,7× mais rápido. O gabarito foi montado com recortes CC0 com estruturas finas sobre fotos reais; o banco de imagens limitou o download de recortes de pessoas e bichos, então cabelo e pelo não estão na conta.
- A super resolução por IA tem PSNR menor que a bicúbica (25,9 contra 27,8 dB) porque recria detalhes em vez de fazer a média dos pixels: a imagem fica muito mais nítida, mas não idêntica ao original. É o comportamento esperado desse tipo de modelo.
- A vetorização perde detalhe fino em relação à foto em pixels; é a troca natural por um arquivo que amplia sem perder qualidade.
- "Nível Apple" não é uma medida objetiva. O que dá para garantir são os números acima, medidos e repetíveis.

---

## Instalação

### Debian e Ubuntu (i386 e x86_64)
Os pacotes servem para 32 e 64 bits (`Architecture: all`).

```sh
sudo apt install ./pixellab_2.0.0_all.deb ./pixellab-ia_2.0.0_all.deb
```

O `apt` instala as dependências (`python3-pyqt5`, `python3-numpy`, `python3-pil`) e as
recomendadas (`python3-opencv`, QtSvg, poppler para PDF, traduções do Qt). Opcionais:
`libheif-examples` (abrir HEIC/AVIF), `pip install pillow-heif` (abrir e salvar HEIC/AVIF),
`dcraw` (revelação RAW completa) e `pip install onnxruntime` (IA mais rápida e LaMa; no i386 não
há onnxruntime, então a IA usa o OpenCV). O `install.sh` faz isso com `--heif` e `--onnx`.

### FreeBSD (i386 e amd64)
```sh
sudo sh install.sh                      # instalador
# ou pacote nativo:
sudo pkg install py311-qt5-pyqt py311-numpy py311-pillow opencv
sh packaging/freebsd/build-pkg.sh && sudo pkg add dist/pixellab-2.0.0.pkg
# ou ports: copie packaging/freebsd/graphics/pixellab para /usr/ports/graphics/
# opções do port: HEIF, PDF, RAW, SVG
```

### pouOS
O PixelLab reconhece o pouOS pelo `/etc/os-release` e:
- usa a GPU diretamente pelo OpenGL e OpenCL quando disponível;
- escolhe o perfil de desempenho pelo hardware (Intel/AMD, ARM, RISC-V);
- oferece suas ferramentas à IA do sistema pelo serviço local:

```sh
pixellab --servico                 # 127.0.0.1:7433; token em ~/.config/pixellab/service-token
pixellab --servico --manifesto     # lista de ferramentas no formato de chamada de funções
```
`GET /tools` devolve o manifesto e `POST /run` executa uma ferramenta (cabeçalhos
`Authorization: Bearer <token>` e `Content-Type: application/json`). O mesmo manifesto fica
instalado em `/usr/share/pixellab/pixellab-tools.json`.

### Qualquer sistema
```sh
sudo ./install.sh                  # dependências + programa em /usr/local
./install.sh --user                # só para você, em ~/.local
./install.sh --ia pixellab-ia_2.0.0_all.deb --onnx   # com os modelos e o ONNX Runtime
sudo ./uninstall.sh
./bin/pixellab                     # rodar sem instalar
```

### Compatibilidade
| Sistema | Versões | Arquiteturas | Observações |
|---|---|---|---|
| Debian | 10 ou mais novo | i386, amd64 (arm64, riscv64 sem teste) | testado: instalação e interface no Ubuntu 24.04 amd64 |
| Ubuntu | 18.04 ou mais novo | i386 (só até 18.04), amd64 | |
| FreeBSD | 13 ou mais novo | i386, amd64 | pacote e port gerados; não testados em máquina FreeBSD real |
| pouOS | atual | Intel/AMD, ARM, RISC-V | integração pelo serviço local e detecção automática |

Requisitos mínimos: Python 3.6+, PyQt5 5.9+, numpy, Pillow. Recomendado: OpenCV 4. Em 32 bits
não há geração de imagens por IA local (Stable Diffusion exige 64 bits); o resto funciona.

---

## Linha de comando
```sh
pixellab --cli info                               # hardware, perfil, modelos, IA do sistema
pixellab --cli remover-fundo fotos/*.jpg -o recortes/
pixellab --cli remover-texto banner.png --sensibilidade 60
pixellab --cli ampliar foto.jpg --fator 4
pixellab --cli aprimorar *.NEF --formato jpg -o reveladas/
pixellab --cli converter iphone.heic --formato png
pixellab --cli converter arte.psd --formato ora   # mantém as camadas
pixellab --cli vetorizar logo.png --modo poster --cores 8
pixellab --cli comando foto.jpg "aumente o contraste e deixe em preto e branco"
pixellab --cli efeito aquarela foto.jpg --formato psd
```

## Atalhos principais
| Ação | Atalho |
|---|---|
| Trocar de modo | Alt+1 … Alt+5 |
| Assistente | Ctrl+K |
| Preferências | Ctrl+, |
| Remover textos e logos / Vetorizar | Ctrl+Shift+T / Ctrl+Shift+V |
| Desfazer / Refazer | Ctrl+Z / Ctrl+Shift+Z |
| Mover a visualização | Espaço + arrastar (ou botão do meio) |
| Ferramentas do Editor | V M L W C B E J G U T I H |
| Tamanho do pincel | [ e ] |
| Comparar foto | \ |
| Ajuda | F1 |

## Para desenvolvedores
```
pixellab/core/        processamento de imagem (sem interface): ajustes, efeitos, formatos, vetorização, documento
pixellab/core/ai/     motor de IA: modelos ONNX, recorte, super resolução, preenchimento, textos e logos
pixellab/ui/          interface Qt5: editor, fotos, quadro, criar, assistente, preferências, aceleração
pixellab/cli.py       linha de comando · pixellab/service.py: serviço local para a IA do sistema
tests/                testes do núcleo e da interface (sem tela), calibração e benchmark
packaging/            .deb (programa e modelos), FreeBSD (pkg e ports)
```
Testes: `python3 tests/test_core.py && python3 tests/test_formats.py && python3 tests/test_gui.py` (sem tela) ·
Benchmark: `python3 tests/benchmark.py PASTA_DE_FOTOS PASTA_SINTÉTICA`

Licença do PixelLab: MIT. Modelos: veja `packaging/models/LICENSES.md`.

## Capturas de tela
| | |
|---|---|
| ![Início](docs/capturas/01-inicio.png) | ![Editor](docs/capturas/02-editor.png) |
| ![Remover textos e logomarcas](docs/capturas/09-editor-remover-texto.png) | ![Efeito com prévia ao vivo](docs/capturas/10-editor-efeito-ao-vivo.png) |
| ![Fotos](docs/capturas/04-fotos.png) | ![Quadro](docs/capturas/06-quadro.png) |
| ![Criar](docs/capturas/07-criar.png) | ![Exportar](docs/capturas/11b-exportar.png) |
