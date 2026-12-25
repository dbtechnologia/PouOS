# Próxima sessão — por onde começar

1. Ler `docs/PENDENCIAS-proxima-sessao.md`. Tem tudo o que o Guilherme pediu até 25/12, por item, e a sequência lógica no fim.
2. Decisões de 25/12:
   - kernel continua FreeBSD (sem trocar para o XNU/PureDarwin);
   - meta imediata: imagem RAW `.img` permanente, sem instaladores, idêntica ao Live (plano W);
   - construir tudo no GitHub Actions deste repositório, a partir do código-fonte (sem subir a ISO):
     - baixar a base FreeBSD 15.1/amd64 e 14.5/i386;
     - instalar os pacotes de `pacotes/*.txt`;
     - aplicar `sistema/`;
     - compilar `apps/sinusoidale-1.4.0`;
     - montar a imagem (GPT: ESP + freebsd-boot + 2 raízes UFS2);
     - testar o boot em QEMU;
     - publicar numa Release em pedaços < 2 GiB (`.img.xz.001…`), com SHA256SUMS e os juntadores para Mac/Linux/Windows;
   - avisos: o workflow abre uma issue em cada erro e na conclusão (para gastar pouca cota da IA).
3. Faltam fontes externas: modelo de IA (`share/pou/ia/modele.gguf`), modelos do PixelLab (`.onnx`) e peças i386 compiladas à mão (llama-server i386). Pedir os endereços ao Guilherme ou recompilar.
4. Regras: não remover nada (exceto os instaladores, pedido dele), padrão pouOS mac style, 64 e 32 bits, 9 línguas, relatório curto e honesto.
