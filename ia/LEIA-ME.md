# IA nativa do pouOS (Assistente IA, sem internet)

Tudo o que a Assistente IA do pouOS precisa para funcionar fica aqui, para não se perder outra vez.

- `modele/` — o modelo `modele.gguf` (Qwen2.5-1.5B-Instruct, quantização Q4_K_M, licença Apache 2.0),
  em partes de 95 MB (`modele.gguf.parte00…`), com `SHA256SUMS`.
  É o mesmo arquivo da ISO de 16/12/2026: 1 117 320 736 bytes,
  SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`.
  Para remontar: `cat modele/modele.gguf.parte* > modele.gguf`.
  Gravado pelo workflow `.github/workflows/guardar-ia.yml` a partir da fonte oficial
  (huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), conferido pela soma SHA-256.
- `llama-i386/llama-server` — o servidor llama.cpp da edição de 32 bits (FreeBSD 14.5 i386), o mesmo
  binário da ISO de 16/12 (o pacote llama-cpp não existe para i386). Depende só de bibliotecas da base.
- Edição de 64 bits: o servidor vem do pacote `llama-cpp` (lista em `pacotes/amd64.txt`).

No sistema: modelo em `/usr/local/share/pou/ia/modele.gguf`, programa `pou-ia` (porta 8765, só local).
Na imagem permanente o modelo fica uma vez só, na partição de 64 bits; a edição de 32 bits o lê
(montagem só de leitura) pelo serviço `pou_ia32`.
A montagem da imagem (`imagem/raiz.sh`) instala tudo isto e confere a soma SHA-256.
