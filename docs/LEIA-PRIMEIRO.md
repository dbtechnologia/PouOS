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

## Sessão de 26/12/2026

- Pedido (12:08): "Releia todas as tarefas e continue, os demais repositórios estão no mesmo github para tudo que precisar conferir."
- Plano W começado em `imagem/` e `.github/workflows/imagem.yml`:
  - `imagem/raiz.sh`: monta uma edição (base FreeBSD oficial, pacotes de `pacotes/*.txt` pelo pkg da própria raiz,
    Sinusoïdale 1.4.0 compilado, overlay e usuário como em `construcao/build.sh`, `sistema/` por cima, instaladores
    movidos para `share/pou/retirados/`, raiz UFS2 gravável, growfs na edição de 64 bits);
  - `imagem/construir.sh`: disco GPT (ESP, gptboot, Légère índice 4, pouOS índice 3 no fim do disco);
  - `sistema/amd64/boot/lua/local.lua`: entrada "32 bits (Leve)" também na imagem (BIOS), lendo a partição Légère;
  - workflow: VM FreeBSD 15.1, teste de boot em QEMU (BIOS e UEFI, telas em artefato), `.img.tar.xz.001…` < 2 GiB,
    SHA256SUMS, juntadores (`imagem/juntar/`), Release pré-lançamento e issue de aviso em cada fim ou erro.
- Rodadas de teste (só a raiz): 64 bits 1172 pacotes, 16 GB; 32 bits 825 pacotes, 9,5 GB; nenhum pacote falhou.
- Ainda fora da imagem: modelo de IA `modele.gguf`, modelos `.onnx` do PixelLab, llama-server i386 (não estão no código-fonte).
- Novidades nos outros repositórios (26/12): Directeur 0.7.0 com repositório pkg próprio (`dbtechnologia/directeur/pacotes`);
  Sinusoïdale 1.4.0 no `main`. A imagem usa por enquanto as versões de `apps/` e `sistema/` (as da ISO de 16/12).

### Resultado de 26–27/12 (rodada 12, run 52038405465)
- Imagem permanente montada (64 bits: 1172 pacotes, 32 bits: 825, nenhum falhou; Sinusoïdale compilado nas duas).
- Teste QEMU: UEFI chegou à área de trabalho Cascata (barra com o piolho, Dock); BIOS à tela de bloqueio Cascata (sessão aberta e bloqueada por inatividade).
- Release pré-lançamento: https://github.com/dbtechnologia/PouOS/releases/tag/imagem-1.0-r12 (partes de 1,9 GB + SHA256SUMS + juntar.command/.sh/.bat + LEIA-ME).
- Causas corrigidas nas rodadas: cache do pkg enchendo a partição de 32 bits; SDK VST3 sem FreeBSD; root_rw_mount=NO herdado do Live;
  arquivos de sistema/ com dono uid 1001 (o ldconfig ignorava /usr/local/lib → dbus, cupsd, SDDM não iniciavam).
- Ainda não testado: hardware real (Wi-Fi, vídeo, áudio), edição Leve pelo menu BIOS, crescimento growfs num disco maior.
- Ainda fora da imagem: modele.gguf, modelos .onnx do PixelLab, llama-server i386.
- Rodada 13 (run 52058726217): Release completa https://github.com/dbtechnologia/PouOS/releases/tag/imagem-1.0-r13 — 3 partes
  (1 992 294 400 + 1 992 294 400 + 1 955 368 320 bytes), SHA256SUMS, juntadores e LEIA-ME; boot UEFI na área de trabalho Cascata,
  sem falhas de serviço nos registros. A r12 ficou incompleta (envio travou; só a .001) — não usar.

### 27/12 — Release imagem-1.0-r18 (run 52143404476)
- Directeur 0.7.0, PixelLab 2.0.0 (com modelos), Sinusoïdale 1.4.1 dos repositórios (só leitura); IA de ia/ (modelo conferido).
- Imagem 32 GB; primeiro boot num disco de 64 GB: p3 35,7 G (64 bits), p5 12,8 G (Flacon, swap), p4 15,3 G (32 bits, no fim).
- pou-memvideo: complemento de 2048 MB registrado em /var/db/pou/memoire-video (QEMU: vesa/scfb, complemento 2048).
- pou_relatorio: registros de cada boot em EFISYS/pouOS-relatorio/.
- Dell N4050 (HD 3000): tela parada na r13; aguardando a pasta pouOS-relatorio.
