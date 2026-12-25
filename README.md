# pouOS 1.0

pouOS 1.0 — código-fonte da entrega de 16/12/2026
ISO correspondente: pouos-1.0-universal.iso, 22.116.581.888 bytes
sha256 4b3cca291d9e850b5bff81aba347d29a6b8e0ddfbad53dfe1171d17ae59706c3

O QUE ESTÁ AQUI
sistema/amd64/ e sistema/i386/
    Todos os arquivos próprios do pouOS, tirados da ISO final (versão em vigor),
    das edições de 64 bits (FreeBSD 15.1, Plasma) e de 32 bits (FreeBSD 14.5, XFCE):
    - ferramentas pou-* (bin, sbin, libexec) e scripts rc.d;
    - configurações (/etc, /conf/base/etc, /usr/local/etc);
    - share/pou: manual, ícones, fundos dinâmicos (Cascata e os demais), EFI, IA;
    - menu de boot (boot/lua, boot/images, loader.conf);
    - temas (SDDM pouos, look-and-feel org.pouos, Breeze modificado, LightDM);
    - Directeur e PixelLab (código Python) e os caches de sistema do Directeur.
construcao/
    Scripts de construção da ISO (build*.sh), ferramentas de edição
    (tools/isoedit.py e outras), overlay original, EFI, listas de pacotes.
    Atenção: o overlay é a fonte das primeiras rodadas. Depois disso, várias
    correções foram feitas direto na ISO; a versão em vigor de cada arquivo é
    a de sistema/.
apps/
    Código-fonte do Sinusoïdale 1.4.0 (com a correção de 16/12 no laço de
    desenho, src/main.cpp e src/app.h), Directeur 0.6.0 e PixelLab 2.0.0;
    integracao-1512/: scripts que instalaram os 3 apps na ISO.
rodada-1612/
    Scripts e arquivos da rodada de 16/12: permanência (pp64.new, pp32.new),
    logo do núcleo, imagens pouOS 1.0, planos de gravação, listas reordenadas,
    gerador dos fundos Cascata, anotações e pendências.
entrega/
    Juntador (modelos 1.0), gerador de partes e manifesto da entrega.
pacotes/
    Lista dos pacotes FreeBSD instalados em cada edição (nome, versão, origem).

O QUE NÃO ESTÁ AQUI (e por quê)
- Sistema base FreeBSD e os ~1.170 (64) / ~830 (32) pacotes de terceiros
  (KDE, XFCE, Firefox, Wine etc.): são binários oficiais do FreeBSD, listados
  em pacotes/. O código deles é público em freebsd.org e nos ports.
- Arquivos grandes de dados: modelo de IA (modele.gguf, 1,1 GB), modelos do
  PixelLab (.onnx) e o banco de pacotes. Estão dentro da ISO.
- Binário compilado do Sinusoïdale: o código está em apps/.

Para montar uma nova ISO é preciso partir da ISO de 16/12 (ou dos scripts de
construcao/ com os pacotes baixados) e aplicar os arquivos de sistema/.
