# Benchmark do PixelLab 2.0

Comparação das ferramentas do PixelLab com ferramentas prontas e métodos de referência,
medida em **8 de dezembro de 2026**. Pode ser repetida com:

```sh
REMBG_PY=/caminho/do/python-com-rembg PIXELLAB_MODELS=/usr/share/pixellab/models \
    python3 tests/benchmark.py PASTA_DE_FOTOS PASTA_SINTÉTICA resultados.json
```

**Imagens:** fotos de licença livre (CC0 e domínio público, Wikimedia Commons e Openverse) de
pessoas, bichos, objetos, comida, flores e ambientes; recortes CC0 com transparência; 42 imagens
sintéticas com textos e logomarcas sobre fotos e fundos lisos, com a máscara verdadeira de cada
letra. Os créditos de cada imagem ficam em `CREDITS.json` junto do conjunto.

**Como cada teste funciona:**
- *Remover fundo:* o objeto recortado é colado sobre uma foto real; a máscara verdadeira é o gabarito. IoU = sobreposição entre a máscara encontrada e a verdadeira. Referência: **rembg**, a ferramenta de código aberto mais usada para isso, com o mesmo modelo IS-Net; o tempo do rembg conta só a inferência, sem carregar o modelo.
- *Super resolução:* a foto é reduzida 4× e ampliada de volta; compara-se com o original. A "nitidez" mede quanto detalhe fino volta (energia do laplaciano em relação ao original).
- *Ruído:* ruído gaussiano conhecido é somado e removido; compara-se com a foto limpa.
- *Textos:* cobertura = parte das letras verdadeiras detectada; falso positivo = parte da imagem marcada sem ter texto.
- *Preenchimento:* a área das letras é preenchida e comparada com a imagem original sem texto.
- *Aprimorar:* as fotos são degradadas (exposição, contraste, cor, saturação) e o aprimoramento automático tenta recuperá-las; ΔE é a diferença de cor percebida até o original. Os coeficientes foram calibrados num grupo de fotos e medidos em outro (validação).
- *Formatos:* uma foto com área transparente é salva e aberta de novo em cada formato.

## Computador do teste
- Sistema: Ubuntu 24.04.5 LTS
- Arquitetura: x86_64 · 64 bits · Intel
- Processador: 2 núcleo(s)
- Memória: 7.8 GB
- Placa de vídeo: não verificada
- Aceleração da tela: desligada (desenho pelo processador)
- OpenCV: 4.6.0 + módulos extras
- OpenCL (GPU no processamento): indisponível
- ONNX Runtime: AzureExecutionProvider, CPUExecutionProvider
- Perfil automático: equilibrado — prévia 1800 px, blocos 512 px, 2 threads

## Remover fundo — 25 composições com gabarito (objetos 3D CC0 com estruturas finas sobre fotos reais)
| Método | IoU | erro médio do alfa | s/imagem |
|---|---|---|---|
| PixelLab (IS-Net + refino de borda) | 0.896 | 0.026 | 1.548 |
| IS-Net sem refino (saída crua do modelo) | 0.897 | 0.024 | 1.490 |
| PixelLab rápido (U²-Net-p + refino) | 0.824 | 0.035 | 0.248 |
| Clássico: GrabCut (sem IA) | 0.371 | 0.145 | 0.532 |
| rembg (ferramenta pronta, modelo isnet-general-use) | 0.903 | 0.023 | 2.606 |

## Super resolução 4× — 16 recortes de 256 px
| Método | PSNR dB | SSIM | nitidez vs original | s/imagem |
|---|---|---|---|---|
| Bicúbica (referência) | 27.831 | 0.765 | 0.024 | 0.000 |
| Lanczos | 27.879 | 0.767 | 0.024 | 0.001 |
| PixelLab clássico (sem modelo) | 27.024 | 0.775 | 0.055 | 0.006 |
| PixelLab Real-ESRGAN (IA) | 25.893 | 0.758 | 0.212 | 0.222 |

## Redução de ruído — 16 fotos, ruído σ=20
| Método | PSNR dB | SSIM | s/imagem |
|---|---|---|---|
| Sem tratamento | 22.394 | 0.547 | 0.000 |
| Desfoque gaussiano | 27.514 | 0.791 | 0.001 |
| Mediana 3×3 | 26.244 | 0.719 | 0.001 |
| Bilateral | 24.563 | 0.643 | 0.004 |
| PixelLab (adaptativo: estima o ruído + médias não locais + filtro guiado) | 27.888 | 0.792 | 0.223 |

## Redução de ruído — outros níveis
| Método | PSNR dB | SSIM |
|---|---|---|
| Desfoque gaussiano — σ=10 | 28.885 | 0.842 |
| PixelLab adaptativo — σ=10 | 31.164 | 0.865 |
| Desfoque gaussiano — σ=35 | 25.313 | 0.694 |
| PixelLab adaptativo — σ=35 | 25.910 | 0.720 |

## Detecção de textos/logomarcas — 41 imagens
| Método | cobertura | falso positivo | s/imagem |
|---|---|---|---|
| PixelLab (PP-OCRv3 + máscara de letras + logos) | 0.944 | 0.016 | 0.187 |
| Clássico: OpenCV MSER (sem IA) | 0.804 | 0.194 | 0.069 |

## Preenchimento da área removida — 20 imagens (máscara verdadeira)
| Método | PSNR na área dB | SSIM | s/imagem |
|---|---|---|---|
| PixelLab IA (LaMa) | 21.969 | 0.983 | 8.041 |
| Preenchimento por conteúdo (shift-map) | 17.468 | 0.975 | 6.647 |
| OpenCV Telea (clássico) | 19.698 | 0.981 | 0.257 |
| Difusão com textura | 21.285 | 0.983 | 1.750 |

## Vetorização — 10 fotos
| Método | PSNR dB | SSIM | SVG KB | s/imagem |
|---|---|---|---|---|
| PixelLab color, 24 cores | 22.611 | 0.601 | 180.808 | 0.425 |
| PixelLab color, 48 cores | 22.750 | 0.601 | 214.769 | 0.722 |
| PixelLab poster, 8 cores | 21.735 | 0.582 | 69.123 | 0.425 |
| Referência: imagem com 24 cores (pixels, sem vetor) | 29.163 | 0.928 | — | — |

## Aprimorar automático — 30 fotos, 45 pares de validação degradados (ΔE CIELAB até o original)
| Método | ΔE médio (menor é melhor) |
|---|---|
| PixelLab (calibrado) | 9.322 |
| Pillow autocontraste | 10.603 |
| PixelLab (antes da calibração) | 14.529 |
| OpenCV CLAHE | 14.826 |
| Mundo cinza + níveis | 16.109 |
| sem correção | 16.589 |

## Formatos — ida e volta de uma foto de 960x640 (salvar e abrir de novo; SVG é vetorizado e ICO reduzido a 256 px por natureza)
| Método | erro médio /255 | KB | salvar s | abrir s | transparência |
|---|---|---|---|---|---|
| PNG (sem perdas, transparência) | 0.000 | 1438 | 0.189 | 0.016 | sim |
| JPEG (fotos) | 1.771 | 303 | 0.030 | 0.017 | não |
| WebP (web, com ou sem perdas) | 2.033 | 279 | 0.440 | 0.022 | sim |
| TIFF (impressão, LZW) | 0.000 | 2116 | 0.032 | 0.013 | sim |
| Photoshop PSD (com camadas) | 0.000 | 4800 | 0.059 | 0.006 | sim |
| OpenRaster (camadas: GIMP, Krita, MyPaint) | 0.000 | 2974 | 0.270 | 0.021 | sim |
| PDF | 1.469 | 351 | 0.014 | 0.082 | não |
| SVG (vetorizado) | 19.975 | 448 | 1.518 | 0.164 | sim |
| GIF | 4.651 | 335 | 0.022 | 0.009 | sim |
| Ícone ICO (vários tamanhos) | 0.000 | 145 | 0.088 | 0.002 | sim |
| BMP | 0.000 | 1800 | 0.014 | 0.004 | não |
| TGA | 0.000 | 2400 | 0.009 | 0.004 | sim |
| PPM | 0.000 | 1800 | 0.011 | 0.004 | não |
| JPEG 2000 | 2.244 | 599 | 0.275 | 0.107 | sim |

## Leitura dos resultados

- **Remover fundo:** empate técnico com o rembg (IoU 0,896 contra 0,903), cerca de 1,7× mais rápido (1,5 s contra 2,6 s por imagem, os dois com o modelo já carregado). O refino de borda praticamente não muda o resultado neste gabarito (erro do alfa 0,026 contra 0,024): ele age em cabelo e pelo, que não estão representados nos recortes que o banco de imagens permitiu baixar. O modo rápido (U²-Net-p, 4,6 MB) serve para computadores modestos e 32 bits.
- **Super resolução:** o Real-ESRGAN tem PSNR menor que a bicúbica porque recria textura em vez de fazer a média dos pixels; a nitidez fica cerca de 9× maior (0,212 contra 0,024). Para quem precisa de fidelidade numérica (ciência, perícia), o modo clássico é a opção.
- **Ruído:** o PixelLab supera os métodos clássicos em PSNR e SSIM nos três níveis medidos.
- **Textos e logomarcas:** a detecção encontra 94% das letras com 1,6% de falso positivo; o método clássico encontra 80% e marca por engano 19% da imagem. No preenchimento, o LaMa é o melhor; sem ele, a difusão com textura fica quase no mesmo nível e por isso passou a ser a reserva automática para textos.
- **Aprimorar:** o resultado calibrado fica mais perto da foto original do que o autocontraste do Pillow, o CLAHE do OpenCV e o mundo cinza.
- **Vetorização:** o SVG perde detalhe fino em relação à imagem em pixels (é a troca natural por um arquivo que amplia sem perder qualidade); com 24 cores, uma foto vira cerca de 180 KB de SVG.
- **Formatos:** os formatos sem perdas voltam idênticos (erro 0); os com perdas ficam abaixo de 2,3/255 em média. O PSD gerado foi conferido com um leitor independente (psd-tools): mesmas camadas, nomes, modos, opacidade, visibilidade e pixels.
