# Modelos de IA do PixelLab — origem e licenças

Todos os modelos rodam no próprio computador, sem internet. Licenças permissivas,
que permitem redistribuição e uso comercial.

| Arquivo | Uso no PixelLab | Origem | Licença |
|---|---|---|---|
| `isnet-general-use.onnx` | Remover fundo / selecionar objeto (alta precisão) | IS-Net (DIS), Xuebin Qin et al.; arquivo ONNX publicado pelo projeto rembg | Apache-2.0 |
| `u2netp.onnx` | Remover fundo / selecionar objeto (leve, 32 bits) | U²-Net-p, Xuebin Qin et al.; arquivo ONNX publicado pelo projeto rembg | Apache-2.0 |
| `text_detection_ppocrv3.onnx` | Detecção de textos (remover textos e logomarcas) | PP-OCRv3 (PaddlePaddle), via OpenCV Zoo. Ajustado pelo PixelLab: removidas as duas operações finais `Squeeze` para compatibilidade com o OpenCV 4.6 (pesos inalterados) | Apache-2.0 |
| `lama_fp32.onnx` | Remoção de objetos, máxima qualidade (requer ONNX Runtime) | LaMa (Samsung AI Center); conversão ONNX: Carve (Hugging Face) | Apache-2.0 |
| `realesrgan-general-x4v3.onnx` | Super resolução 2×/4× | Real-ESRGAN (Xintao Wang et al.); exportação ONNX: Qualcomm AI Hub. Pesos externos unidos em um arquivo | BSD-3-Clause |

Somas SHA-256 conferidas pelo aplicativo ao baixar:

```
60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a  isnet-general-use.onnx
309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8  u2netp.onnx
17ca46a5382e338997cb1828fdf9120aae4445792eb2b36b1c53065f9bdd81c7  text_detection_ppocrv3.onnx
1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6  lama_fp32.onnx
3adacc9fd12437f45927422d66742e4e58965aa63585f54d8047976d850ed31e  realesrgan-general-x4v3.onnx
```
