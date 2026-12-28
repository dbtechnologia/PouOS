#!/bin/sh
#
# Juntar-pouOS — junta as partes baixadas e recria a ISO do pouOS.
# Mac: dê dois cliques (na primeira vez: botão direito > Abrir).
# Linux: sh Juntar-pouOS.command
#
# Coloque este arquivo na mesma pasta das partes
# (pouos-0.1-amd64.part00.tar.xz, part01, ...), por exemplo em Downloads.

cd "$(dirname "$0")" || exit 1
ls pouos-0.1-amd64.part*.tar.xz >/dev/null 2>&1 || cd "$HOME/Downloads" 2>/dev/null

ISO=pouos-0.1-amd64.iso
pausa() { printf "Pressione Enter para sair. "; read -r _; }

echo "== pouOS : junção das partes =="
set -- pouos-0.1-amd64.part*.tar.xz
if [ ! -f "$1" ]; then
  echo "Nenhuma parte encontrada. Coloque este arquivo na pasta das partes."
  pausa; exit 1
fi
echo "Partes encontradas: $#"

# Confere se a sequência está completa (part00, part01, ... sem buracos)
i=0
for p in "$@"; do
  esperado=$(printf 'pouos-0.1-amd64.part%02d.tar.xz' "$i")
  if [ "$p" != "$esperado" ]; then
    echo "Falta a parte $esperado. Baixe-a e rode de novo."; pausa; exit 1
  fi
  i=$((i + 1))
done

rm -f "$ISO"
n=0
for p in "$@"; do
  n=$((n + 1))
  echo "[$n/$#] $p"
  if ! tar -xJf "$p"; then
    echo "Erro ao descompactar $p: o arquivo está incompleto. Baixe-o de novo."
    pausa; exit 1
  fi
  for pedaco in $(tar -tJf "$p" | grep '\.piece'); do
    cat "$pedaco" >> "$ISO" && rm -f "$pedaco"
  done
done

echo "Conferindo a integridade da ISO..."
esperado=$(cut -d' ' -f1 pouos-0.1-amd64.iso.sha256)
if command -v shasum >/dev/null 2>&1; then
  obtido=$(shasum -a 256 "$ISO" | cut -d' ' -f1)
else
  obtido=$(sha256sum "$ISO" | cut -d' ' -f1)
fi
if [ "$esperado" = "$obtido" ]; then
  echo "OK: $ISO está íntegra, em $(pwd)"
  printf "Apagar as partes para liberar espaço? [s/N] "; read -r r
  case "$r" in s|S) rm -f "$@"; echo "Partes apagadas." ;; esac
else
  echo "ATENÇÃO: a soma de verificação não confere. Baixe as partes de novo."
fi
pausa
