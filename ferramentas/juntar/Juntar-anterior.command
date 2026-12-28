#!/bin/sh
#
# Juntar-pouOS — junta as partes baixadas e recria a ISO do pouOS.
#
# Funciona em qualquer macOS / Mac OS X (usa só o /bin/sh e ferramentas que já vêm no Mac)
# e em Linux.  Se o duplo clique falhar, abra o Terminal e digite:  sh  (espaço)  e arraste
# este arquivo para a janela do Terminal; depois aperte Enter. Esse jeito nunca precisa de
# permissão de execução e evita o bloqueio do Gatekeeper.
#
# Procura as partes na pasta deste arquivo, na pasta atual e em Downloads, Mesa/Desktop e Documentos.
# Na primeira passada ele confere TODAS as partes de uma vez e lista tudo o que falta ou está incompleto.

LC_ALL=C; export LC_ALL
BASE=pouos-0.1-amd64
ISO=$BASE.iso
TOTAL=30
ISO_SHA=db332d995341fb648855eef04ad429dc99d510e7d36498a4b1a25da00cf61a00
ISO_BYTES=12718112768
# numero|arquivo|bytes|sha256
MANIFESTE='00|pouos-0.1-amd64.part00.tar.xz|173052456|c3682f06a0a56e5167c7763804b7b2880920063b23e537b44d7aa5ab3b05a472
01|pouos-0.1-amd64.part01.tar.xz|108023404|f647bb908b8c595fc14f5a7ce72d001c5ded87cd673377cc089ed06f593ea8a1
02|pouos-0.1-amd64.part02.tar.xz|183501988|10529018dff04294e5c5c71760339e43c594576c9f31264624d154e5f1be4b9f
03|pouos-0.1-amd64.part03.tar.xz|181137228|285b1d343a4ffa3beb25fcbff72c368814e2b1a8b23745c8893b2ffa12901e97
04|pouos-0.1-amd64.part04.tar.xz|181791288|a9caec884df4ab3ddd506c2489a0e4cbdc803cb96ad4f33b8c0a3056e7ac42f2
05|pouos-0.1-amd64.part05.tar.xz|133204436|89a7d31b4fcd37db8ae31a17c05e6b5ec029b04cea27d92d1dce30b0af9470af
06|pouos-0.1-amd64.part06.tar.xz|125254076|e8ebec6c01479bc78537d316f62f26866a86913da666b2ecf905b5c9257c06fe
07|pouos-0.1-amd64.part07.tar.xz|168579024|4e021c35f1ed6bb63fa242bc8ccc47a591dfaae1163f3a48e2989f800f120471
08|pouos-0.1-amd64.part08.tar.xz|158152440|4760368f0d30246bda8e080ee6bb6161bcfb466d622acc65fd174ee38d12687e
09|pouos-0.1-amd64.part09.tar.xz|148086788|9e5e0a801f710adf1db7f5426a8a2cf11e1ffc630b9076519ea26d786dfea8cb
10|pouos-0.1-amd64.part10.tar.xz|178574232|67440eb3a16cd16df35e369f6d79a616f3331cd2c157b090adf5bfd3926482fe
11|pouos-0.1-amd64.part11.tar.xz|182468332|0c82ac346767df6045359caeccaa0b029ba2b0aa2d638ac4f9e332e607596d7a
12|pouos-0.1-amd64.part12.tar.xz|159083356|9a2643698ad0bf85d3e640be694829611bced23dd02d946f3e0b71aad5615aa9
13|pouos-0.1-amd64.part13.tar.xz|167289428|0cce0669cd6fbf234ed32e7d9f97f7cac0c664d602aa8afa7e01683f32178d5f
14|pouos-0.1-amd64.part14.tar.xz|136843920|92242e7d171c8ac7d5fc265dd7cdf1467e89eaf84cfddd8a9ad832ee9d20a439
15|pouos-0.1-amd64.part15.tar.xz|166973304|6bd1a3479572850b0a8e2ab8b6674482a476ef2bd62fc92bff06739c1edd3a5b
16|pouos-0.1-amd64.part16.tar.xz|130744864|9c079db3201c372547bfe9b4443aeab4c6887305b000128de6256d7b895d8122
17|pouos-0.1-amd64.part17.tar.xz|179564732|4f502e100b2dbfbfcafe4f18a3feb3b9639f1c5c7727501acdaa52885c003621
18|pouos-0.1-amd64.part18.tar.xz|179443500|33b6adbe82de71433c902f7db7b6ca513d4179633ea31e504cbee57e37a15fb1
19|pouos-0.1-amd64.part19.tar.xz|181266344|1c4cede459d03c3a3ea13798a320fe11c58752f1643a3d129e534933ec7c96d5
20|pouos-0.1-amd64.part20.tar.xz|181139212|f357fa82f17a00045f096731452a51e0fe6730067ca10ca393f1fbabdb641479
21|pouos-0.1-amd64.part21.tar.xz|181437224|afb7fe83dffc93690ebc7e04de3b85237e712906de6ee88dab401fe4914d9ec5
22|pouos-0.1-amd64.part22.tar.xz|124147056|153c6282584e5d856bc0d346a5d6b746e4061b44bddad4c64723b693dd42d29c
23|pouos-0.1-amd64.part23.tar.xz|57503240|2df736e8c542ce8e64a0e5342af9a5c2f4bb0c9fa0117c15e62757b888ec5fec
24|pouos-0.1-amd64.part24.tar.xz|80681764|7bcdc320bb146166ffb662955921284434f2e0cc7d8142c36fc04ef5eec69055
25|pouos-0.1-amd64.part25.tar.xz|51894792|77f1ef18eea15c4001db2e4f5f29841ec1fad007227317ee6df171134e02eb80
26|pouos-0.1-amd64.part26.tar.xz|30104760|fb7289cd02fcf3abd20c7b57b09080d46a8c8c45fd13dcd0c748420996b33d7a
27|pouos-0.1-amd64.part27.tar.xz|100255932|eb498d60d001c56ae09cf6b4bd3239da6e88c33d8da0c6a4de404dd6f3baa3ee
28|pouos-0.1-amd64.part28.tar.xz|153720216|df9c4ccd0d68ca5439239e02b09f3102093d4c8a4ee851530fe7d65ed2c51c67
29|pouos-0.1-amd64.part29.tar.xz|11846948|9ae630f0cfa39b8bb47eb75bd28602ba7893a0f689f2e61ad6c6c8cea96284ff'

pausa() { printf "Pressione Enter para sair. "; read -r _ 2>/dev/null </dev/tty || read -r _ || true; }
tamanho() { wc -c < "$1" | tr -d ' '; }
sha() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | awk '{print $1}'
  elif command -v openssl >/dev/null 2>&1; then openssl dgst -sha256 "$1" 2>/dev/null | awk '{print $NF}'
  elif command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'
  else echo ""; fi
}

# --- pasta do script e pasta de trabalho (onde a ISO será criada) ---
AQUI="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"; [ -n "$AQUI" ] || AQUI="$PWD"
DEST="$AQUI"
if [ ! -w "$DEST" ]; then
  if [ -d "$HOME/Downloads" ] && [ -w "$HOME/Downloads" ]; then DEST="$HOME/Downloads"; else DEST="$HOME"; fi
fi
LOG="$DEST/pouOS-juntar.log"
reg() { printf '%s\n' "$*" >> "$LOG" 2>/dev/null; }
: > "$LOG" 2>/dev/null
reg "pouOS juntar — $(date)"
reg "sistema: $(uname -a 2>&1)"
command -v sw_vers >/dev/null 2>&1 && reg "macOS: $(sw_vers -productVersion 2>&1)"
reg "tar: $(tar --version 2>&1 | head -1)"
for f in xz python3 openssl shasum sha256sum; do
  if command -v "$f" >/dev/null 2>&1; then reg "tem $f: $(command -v $f)"; else reg "sem $f"; fi
done
reg "script: $0  pasta do script: $AQUI  destino: $DEST"

PASTAS="$AQUI
$PWD
$DEST
$HOME/Downloads
$HOME/Transferências
$HOME/Desktop
$HOME/Área de Trabalho
$HOME/Documents
$HOME/Documentos"
PASTAS=$(printf '%s\n' "$PASTAS" | awk '!s[$0]++')

fim() { rm -rf "$T"; echo ""; echo "(Se precisar de ajuda, mande o arquivo $LOG)"; pausa; exit "${1:-1}"; }

echo "== pouOS : junção das partes ($TOTAL partes esperadas) =="
echo "A ISO será criada em: $DEST"
T="$DEST/.pouos-tmp.$$"
rm -rf "$T"; mkdir -p "$T" || { echo "Não consegui criar a pasta temporária em $DEST."; pausa; exit 1; }
trap 'rm -rf "$T"; echo; echo "Interrompido."; exit 130' INT TERM HUP

: > "$T/ok"; : > "$T/falta"; : > "$T/incompleta"; : > "$T/pastas"
printf '%s\n' "$MANIFESTE" | while IFS='|' read -r num nome bytes shaesp; do
  [ -n "$nome" ] || continue
  # 1) a parte .tar.xz completa
  printf '%s\n' "$PASTAS" | while IFS= read -r d; do
    [ -n "$d" ] && [ -f "$d/$nome" ] || continue
    tam=$(tamanho "$d/$nome")
    if [ "$tam" = "$bytes" ]; then
      echo "$num|$d/$nome" >> "$T/ok"; echo "$d" >> "$T/pastas"; echo achou > "$T/achou.$num"; break
    else echo "$num|$nome|$d|$tam|$bytes" >> "$T/incompleta.$num"; fi
  done
  # 2) já descompactada por outro programa (The Unarchiver, Keka...): o pedaço .pieceNN
  if [ ! -f "$T/achou.$num" ]; then
    printf '%s\n' "$PASTAS" | while IFS= read -r d; do
      [ -n "$d" ] && [ -d "$d" ] || continue
      p=$(find "$d" -maxdepth 2 -type f -name "$BASE.iso.piece$num" 2>/dev/null | head -1)
      if [ -n "$p" ] && [ -s "$p" ]; then
        echo "$num|$p" >> "$T/ok"; echo "$d" >> "$T/pastas"; echo achou > "$T/achou.$num"; break
      fi
    done
  fi
  if [ ! -f "$T/achou.$num" ]; then
    if [ -f "$T/incompleta.$num" ]; then cat "$T/incompleta.$num" >> "$T/incompleta"
    else echo "$num|$nome|$bytes" >> "$T/falta"; fi
  fi
done

n_ok=$(wc -l < "$T/ok" | tr -d ' ')
n_falta=$(wc -l < "$T/falta" | tr -d ' ')
n_inc=$(wc -l < "$T/incompleta" | tr -d ' ')
echo "Partes completas encontradas: $n_ok de $TOTAL"
reg "encontradas $n_ok de $TOTAL; faltam $n_falta; incompletas $n_inc"
if [ "$n_ok" -gt 0 ]; then
  echo "Pastas onde estão:"; sort -u "$T/pastas" | sed 's/^/   /'
  if [ "$(sort -u "$T/pastas" | wc -l | tr -d ' ')" -gt 1 ]; then echo "(estão em pastas diferentes: tudo bem, o script usa cada uma onde está)"; fi
fi
if [ "$n_inc" -gt 0 ]; then
  echo ""; echo "INCOMPLETAS ($n_inc) — o download parou antes do fim; baixe de novo:"
  while IFS='|' read -r num nome d tam esp; do echo "   $nome  (em $d: $tam de $esp bytes)"; reg "incompleta $nome $tam/$esp"; done < "$T/incompleta"
fi
if [ "$n_falta" -gt 0 ]; then
  echo ""; echo "FALTAM ($n_falta) — não estão em nenhuma das pastas procuradas:"
  while IFS='|' read -r num nome bytes; do echo "   $nome"; reg "falta $nome"; done < "$T/falta"
fi
if [ "$n_falta" -gt 0 ] || [ "$n_inc" -gt 0 ]; then
  echo ""
  echo "Baixe o que está listado acima e coloque na pasta $AQUI (ou em Downloads)."
  echo "Depois rode este script de novo."
  echo "Dica (macOS recente): se as partes estão em Downloads/Mesa/Documentos e o Mac pediu"
  echo "permissão para o Terminal acessar a pasta, clique em OK; ou copie tudo para uma só pasta."
  fim 1
fi

if [ "${VERIFICAR:-0}" = 1 ]; then
  echo "Verificando a soma de cada parte (demora um pouco)..."
  ruim=0
  while IFS='|' read -r num caminho; do
    case "$caminho" in *.tar.xz) ;; *) continue ;; esac
    esperado=$(printf '%s\n' "$MANIFESTE" | grep "^$num|" | cut -d'|' -f4)
    if [ "$(sha "$caminho")" != "$esperado" ]; then echo "   CORROMPIDA: $caminho"; reg "corrompida $caminho"; ruim=1; fi
  done < "$T/ok"
  [ "$ruim" = 0 ] || { echo "Baixe de novo as partes corrompidas e rode outra vez."; fim 1; }
fi

# espaço livre (a ISO cresce pouco a pouco; cada parte é aberta e apagada em seguida)
livre=$(df -Pk "$DEST" 2>/dev/null | awk 'NR==2 {print $4}')
need=$(( (ISO_BYTES + ${POUOS_MARGEM:-1000000000}) / 1024 ))
reg "espaço livre: ${livre:-?} KB; preciso: $need KB"
if [ -n "$livre" ] && [ "$livre" -lt "$need" ]; then
  echo "Espaço insuficiente em $DEST: livre $((livre / 1048576)) GB, preciso de cerca de $((need / 1048576)) GB."
  echo "Libere espaço ou rode o script de uma pasta/disco com mais espaço (as partes podem ficar onde estão)."
  fim 1
fi

# --- descompactar uma parte .tar.xz em uma pasta (tenta vários métodos) ---
extrair() {
  p="$1"; x="$2"
  rm -rf "$x"; mkdir -p "$x"
  tar -xf "$p" -C "$x" 2>>"$LOG" && return 0
  rm -rf "$x"; mkdir -p "$x"; tar -xJf "$p" -C "$x" 2>>"$LOG" && return 0
  if command -v xz >/dev/null 2>&1; then
    rm -rf "$x"; mkdir -p "$x"; xz -dc "$p" 2>>"$LOG" | tar -xf - -C "$x" 2>>"$LOG" && return 0
  fi
  pyok=1
  if [ "$(uname -s)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1; then pyok=0; fi
  if [ "$pyok" = 1 ] && command -v python3 >/dev/null 2>&1; then
    rm -rf "$x"; mkdir -p "$x"
    python3 -c 'import lzma,sys,shutil; shutil.copyfileobj(lzma.open(sys.argv[1]), sys.stdout.buffer)' "$p" 2>>"$LOG" | tar -xf - -C "$x" 2>>"$LOG" && return 0
  fi
  return 1
}

cd "$DEST" || exit 1
rm -f "$ISO"
sort "$T/ok" > "$T/ok.s"
i=0
while IFS='|' read -r num caminho; do
  i=$((i + 1))
  echo "[$i/$TOTAL] $caminho"
  reg "parte $num: $caminho"
  case "$caminho" in
    *.tar.xz)
      if ! extrair "$caminho" "$T/x"; then
        esperado=$(printf '%s\n' "$MANIFESTE" | grep "^$num|" | cut -d'|' -f4)
        if [ "$(sha "$caminho")" != "$esperado" ]; then echo "A parte $caminho está corrompida (soma diferente). Baixe-a de novo."
        else
          echo "Este computador não conseguiu descompactar $caminho (a parte está íntegra)."
          echo "Soluções: (a) instale o xz  (Terminal: brew install xz  — ou baixe o The Unarchiver / Keka, grátis);"
          echo "          (b) descompacte as partes com o The Unarchiver/Keka (dois cliques em cada uma) e rode este"
          echo "              script de novo: ele acha sozinho os pedaços já descompactados."
        fi
        fim 1
      fi
      achou=0
      for pedaco in "$T"/x/*.piece*; do
        [ -f "$pedaco" ] || continue
        achou=1
        cat "$pedaco" >> "$ISO" || { echo "Erro ao gravar a ISO (disco cheio?)."; fim 1; }
      done
      [ "$achou" = 1 ] || { echo "A parte $caminho não contém o pedaço esperado."; fim 1; }
      rm -rf "$T/x" ;;
    *)
      cat "$caminho" >> "$ISO" || { echo "Erro ao gravar a ISO (disco cheio?)."; fim 1; } ;;
  esac
done < "$T/ok.s"

echo "Conferindo a integridade da ISO (pode levar alguns minutos)..."
obtido=$(sha "$ISO")
reg "tamanho da ISO: $(tamanho "$ISO") (esperado $ISO_BYTES); sha obtido: $obtido"
if [ -z "$obtido" ]; then
  echo "Este computador não tem sha256sum, openssl nem shasum: não deu para conferir a soma."
  echo "Tamanho da ISO: $(tamanho "$ISO") bytes (esperado $ISO_BYTES)."
elif [ "$obtido" = "$ISO_SHA" ]; then
  echo "OK: $ISO está íntegra, em $DEST"
  printf "Apagar as partes para liberar espaço? [s/N] "; r=""; read -r r || true
  case "$r" in s|S)
    printf '%s\n' "$MANIFESTE" | while IFS='|' read -r num nome bytes shaesp; do
      printf '%s\n' "$PASTAS" | while IFS= read -r d; do
        [ -n "$d" ] && [ -f "$d/$nome" ] && [ "$(tamanho "$d/$nome")" = "$bytes" ] && { rm -f "$d/$nome"; break; }
      done
    done; echo "Partes apagadas." ;;
  esac
else
  echo "ATENÇÃO: a soma de verificação da ISO não confere (esperado $ISO_SHA, obtido $obtido)."
  echo "Alguma parte veio corrompida. Rode de novo com VERIFICAR=1 para apontar qual:"
  echo "   VERIFICAR=1 sh Juntar-pouOS.command"
  rm -rf "$T"; pausa; exit 1
fi
rm -rf "$T"
pausa
