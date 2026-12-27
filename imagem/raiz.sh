#!/bin/sh
# pouOS 1.0 — monta a raiz permanente de uma edição (roda DENTRO da VM FreeBSD do GitHub Actions)
# uso: sh imagem/raiz.sh amd64|i386 [ponto-de-montagem]
#   com ponto de montagem: instala na partição já montada (imagem/construir.sh)
#   sem: cria um arquivo UFS de teste em saida/raiz-<edição>.ufs (etapa 1)
# Segue os passos de construcao/build.sh, sem a parte "Live em CD" (cd9660, diskless) e sem os instaladores.
set -eu
ED="$1"
W="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$W/saida"; mkdir -p "$OUT"
LOG="$OUT/relatorio-$ED.txt"; : > "$LOG"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
if [ "$ED" = amd64 ]; then REL=15.1-RELEASE; ROTULO=pouOS; DESKTOP=plasma; EDITION="Plasma"
else REL=14.5-RELEASE; ROTULO=pouOS_Legere; DESKTOP=xfce; EDITION="Légère"; fi
MD=""
if [ $# -ge 2 ]; then R="$2"
else
  R=/mnt/raiz-$ED; mkdir -p "$R"
  UFS="$OUT/raiz-$ED.ufs"; rm -f "$UFS"; truncate -s 40G "$UFS"
  MD=$(mdconfig -a -t vnode -f "$UFS"); newfs -U -j -L "$ROTULO" /dev/$MD >/dev/null; mount -o noatime /dev/$MD "$R"
fi
log "raiz $ED em $R"

# 1. base oficial do FreeBSD
for c in base kernel; do
  fetch -q -o /tmp/$c-$ED.txz "https://download.freebsd.org/releases/$ED/$REL/$c.txz"
  tar -xpf /tmp/$c-$ED.txz -C "$R"; rm -f /tmp/$c-$ED.txz
done
cp /etc/resolv.conf "$R/etc/"
log "base $REL instalada: $(du -sh "$R" | cut -f1)"

# 2. pacotes (lista da entrega de 16/12; versões atuais do repositório oficial)
# instala com o pkg da própria raiz (chroot): o ABI vem dos binários da edição
export ASSUME_ALWAYS_YES=yes IGNORE_OSVERSION=yes
mount -t devfs devfs "$R/dev"
# cache dos pacotes fora da partição (no disco do runner), como em construcao/build.sh
mkdir -p "$OUT/pkgcache-$ED" "$R/var/cache/pkg"
mount -t nullfs "$OUT/pkgcache-$ED" "$R/var/cache/pkg"
C="chroot $R env ASSUME_ALWAYS_YES=yes IGNORE_OSVERSION=yes"
$C /usr/sbin/pkg bootstrap -f -y >>"$LOG" 2>&1
$C pkg update -f >>"$LOG" 2>&1
$C pkg rquery -a '%n' | sort -u > /tmp/disp-$ED
cut -d' ' -f1 "$W/pacotes/$ED.txt" | sort -u > /tmp/quer-$ED
comm -12 /tmp/quer-$ED /tmp/disp-$ED > /tmp/inst-$ED
comm -23 /tmp/quer-$ED /tmp/disp-$ED > "$OUT/pacotes-ausentes-$ED.txt"
log "pacotes: $(wc -l < /tmp/quer-$ED) pedidos, $(wc -l < /tmp/inst-$ED) disponíveis, $(wc -l < "$OUT/pacotes-ausentes-$ED.txt") ausentes (pacotes-ausentes-$ED.txt)"
[ -s /tmp/inst-$ED ] || { log "ERRO: nenhum pacote disponível"; exit 1; }
: > "$OUT/pacotes-falharam-$ED.txt"
rm -f /tmp/lote-$ED-*
split -l 150 /tmp/inst-$ED /tmp/lote-$ED-
for l in /tmp/lote-$ED-*; do
  if ! $C pkg install -y $(cat "$l") >>"$LOG" 2>&1; then
    log "lote $(basename $l) falhou; instalando um a um"
    for n in $(cat "$l"); do $C pkg install -y "$n" >>"$LOG" 2>&1 || echo "$n" >> "$OUT/pacotes-falharam-$ED.txt"; done
  fi
done
N=$($C pkg query -a '%n' | wc -l)
log "pacotes instalados: $N; falharam: $(wc -l < "$OUT/pacotes-falharam-$ED.txt"); tamanho $(du -sh "$R" | cut -f1)"
[ "$N" -ge $(( $(wc -l < /tmp/quer-$ED) * 9 / 10 )) ] || { log "ERRO: menos de 90% dos pacotes instalados"; FALHA=1; }

# 3. Sinusoïdale 1.4.0 (código de apps/, com a correção de 16/12), compilado na própria edição
$C pkg query -a '%n' | sort > /tmp/antes-$ED
$C pkg install -y cmake >>"$LOG" 2>&1 || log "aviso: cmake indisponível"
rm -rf "$R/tmp/sinusoidale"; cp -R "$W/apps/sinusoidale-1.4.0" "$R/tmp/sinusoidale"
# SDK VST3: o FreeBSD usa o mesmo ramo do Linux (só na cópia de compilação; o código em apps/ fica igual)
sed -i '' 's/(defined (__linux__) [&][&] __linux__)$/& || defined (__FreeBSD__)/' \
  "$R/tmp/sinusoidale/third_party/vst3/pluginterfaces/base/fplatform.h"
grep -q '__FreeBSD__' "$R/tmp/sinusoidale/third_party/vst3/pluginterfaces/base/fplatform.h" || log "aviso: ajuste VST3/FreeBSD não aplicado"
if chroot "$R" /bin/sh -c 'cd /tmp/sinusoidale && cmake -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local && cmake --build build -j "$(sysctl -n hw.ncpu)" && cmake --install build && strip /usr/local/bin/sinusoidale' >>"$LOG" 2>&1
then log "Sinusoïdale compilado: $(ls -l "$R/usr/local/bin/sinusoidale" | awk '{print $5}') bytes"
else log "ERRO: Sinusoïdale não compilou"; FALHA=1; fi
rm -rf "$R/tmp/sinusoidale"
# retira só o que entrou para compilar (cmake e dependências novas)
$C pkg query -a '%n' | sort > /tmp/depois-$ED
EXTRA=$(comm -13 /tmp/antes-$ED /tmp/depois-$ED | tr '\n' ' ')
[ -n "$EXTRA" ] && $C pkg delete -y $EXTRA >>"$LOG" 2>&1 || true
$C pkg clean -a -y >/dev/null 2>&1 || true
umount "$R/var/cache/pkg"; rm -rf "$OUT/pkgcache-$ED"

# 4. overlay e identidade (como em construcao/build.sh, etapa 4)
for d in "$W/construcao/overlay/common" "$W/construcao/overlay/$DESKTOP"; do
  [ -d "$d" ] || continue
  ( cd "$d" && find . -type f ) | while read -r f; do
    mkdir -p "$(dirname "$R/$f")"
    if [ -x "$d/$f" ]; then m=0755; else m=0644; fi
    install -m "$m" "$d/$f" "$R/$f"
  done
done
mkdir -p "$R/usr/local/share/pou/autostart-optionnel"
for a in baloo_file geoclue-demo-agent org.fcitx.Fcitx5 vboxclient; do
  f="$R/usr/local/etc/xdg/autostart/$a.desktop"
  [ -f "$f" ] && mv "$f" "$R/usr/local/share/pou/autostart-optionnel/"
done
mkdir -p "$R/usr/local/etc/pou"; echo "$DESKTOP" > "$R/usr/local/etc/pou/desktop"
cat "$W/construcao/overlay/login.conf.pou" >> "$R/etc/login.conf"
chroot "$R" cap_mkdb /etc/login.conf
chroot "$R" pw useradd pou -m -c "pouOS" -G wheel,video,operator -s /bin/sh -L pou_fr -w none
chroot "$R" su -l pou -c "xdg-user-dirs-update" >/dev/null 2>&1 || true

# 5. arquivos do pouOS (versão em vigor da ISO de 16/12) por cima de tudo
# dono root:wheel em tudo (o checkout do Actions pertence ao usuário do runner; com "cp -a" a raiz e
# /usr/local/lib ficavam com uid 1001 e o ldconfig do boot ignorava as bibliotecas dos pacotes)
tar -cf - -C "$W/sistema/$ED" --uid 0 --gid 0 . | tar -xpf - -C "$R"
log "arquivos pouOS aplicados: $(find "$W/sistema/$ED" -type f | wc -l)"
chmod 0755 "$R"/usr/local/bin/pou-* "$R"/usr/local/sbin/pou-* "$R"/usr/local/etc/rc.d/pou_* 2>/dev/null || true
[ -f "$R/usr/local/etc/doas.conf" ] && chmod 0600 "$R/usr/local/etc/doas.conf"
chroot "$R" chown -R pou:pou /home/pou
# conferência: pastas do sistema com dono root (o uid 1001 é também o usuário pou, dono legítimo de /var/mail/pou)
ERR=""
for d in / /etc /boot /usr /usr/local /usr/local/lib /usr/local/bin /usr/local/etc /usr/local/share; do
  [ "$(stat -f %u "$R$d")" = 0 ] || ERR="$ERR $d"
done
[ -z "$ERR" ] || { log "ERRO: pastas do sistema sem dono root:$ERR"; FALHA=1; }
log "dono da raiz: $(stat -f '%Su:%Sg' "$R"), /usr/local/lib: $(stat -f '%Su:%Sg' "$R/usr/local/lib")"
if [ "$DESKTOP" = plasma ]; then chroot "$R" sysrc -f /etc/rc.conf sddm_enable=YES >/dev/null
else chroot "$R" sysrc -f /etc/rc.conf lightdm_enable=YES >/dev/null; fi
sed -i '' -e 's|%s/%m (%h)|pouOS/%m (%h)|' "$R/etc/gettytab"

# 6. sistema permanente: sem instaladores (cópias guardadas), raiz UFS2 gravável
RET="$R/usr/local/share/pou/retirados"
for f in usr/local/sbin/pou-install usr/local/share/applications/pouos-installer.desktop \
         usr/local/etc/rc.d/pou_installe usr/local/share/pou/volume/installeur; do
  [ -e "$R/$f" ] || continue
  mkdir -p "$RET/$(dirname "$f")"; mv "$R/$f" "$RET/$f"
done
chmod -R a-x "$RET/usr/local/etc/rc.d" 2>/dev/null || true
log "instaladores retirados para share/pou/retirados: $(find "$RET" -type f 2>/dev/null | wc -l) arquivos"
cat > "$R/etc/fstab" <<F
/dev/gpt/$ROTULO	/	ufs	rw,noatime	1	1
tmpfs	/tmp	tmpfs	rw,mode=1777	0	0
F
[ "$ED" = amd64 ] && chroot "$R" sysrc -f /etc/rc.conf growfs_enable=YES >/dev/null
# o Live mantém a raiz (CD) só de leitura; no sistema permanente a raiz UFS2 é gravável
chroot "$R" sysrc -f /etc/rc.conf root_rw_mount=YES >/dev/null
# conferência dos serviços que o Live inicia antes da sessão gráfica
chroot "$R" /usr/local/bin/dbus-daemon --system --print-pid --fork >/tmp/dbus-$ED.pid 2>>"$LOG" \
  && { log "dbus: configuração OK"; kill "$(cat /tmp/dbus-$ED.pid)" 2>/dev/null || true; } || log "AVISO: dbus não inicia na raiz (ver acima)"
rm -f "$R/var/run/dbus/pid" "$R/var/run/dbus/system_bus_socket"
# mesmo teste pelo caminho do boot (rc.subr + rc.conf do pouOS), com a saída de erro no relatório
for sv in dbus cupsd; do
  if chroot "$R" /bin/sh -c "/usr/local/etc/rc.d/$sv onestart && /usr/local/etc/rc.d/$sv onestop" >>"$LOG" 2>&1
  then log "$sv: inicia pelo rc"; else log "AVISO: $sv não inicia pelo rc (saída acima)"; fi
done
rm -f "$R/var/run/dbus/pid" "$R/var/run/dbus/system_bus_socket"
rm -f "$R/etc/diskless"
mkdir -p "$R/compat/linux/dev/fd" "$R/compat/linux/dev/shm" "$R/compat/linux/proc" "$R/compat/linux/sys" \
         "$R/compat/linux/tmp" "$R/compat/linux/home"
touch "$R/etc/pou-imagem"
[ "$ED" = i386 ] && touch "$R/boot/pou-legere"
rm -f "$R/etc/resolv.conf"
umount "$R/dev"

df -h "$R" | tee -a "$LOG"
if [ -n "$MD" ]; then umount "$R"; mdconfig -d -u ${MD#md}; fi
log "fim $ED"
[ "${FALHA:-0}" = 0 ]
