#!/usr/bin/env python3
"""appsiso.py — atualização do PixelLab 2.0.0, do Directeur 0.6.0 e do Sinusoïdale 1.4.0 nas duas edições da ISO pouOS.

Uso: POU_JOURNAL=... appsiso.py ISO PLANO.json

PLANO.json: {"agrandir_mio": N,
             "retirer": {"amd64": [caminhos], "i386": [...]},
             "poser":   [[edição, caminho, arquivo_local, modo_octal], ...]}

Conteúdo idêntico (modelos de IA, módulos Python, ícones) é gravado UMA vez e apontado pelas duas edições."""
import hashlib, json, os, sys, importlib.machinery

g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
BLK = 2048

# --- alocação compartilhada: mesmo conteúdo -> mesmos blocos (o bloco é relativo à partição 3 nas duas edições)
_memo = {}
_orig_allouer = g.Zone.allouer


def allouer_partage(self, data):
    if len(data) < BLK or not any(data):          # bloco vazio = novo diretório : nunca compartilhado
        return _orig_allouer(self, data)
    h = hashlib.sha256(data).hexdigest()
    if h not in _memo:
        _memo[h] = _orig_allouer(self, data)
    return _memo[h]


g.Zone.allouer = allouer_partage


def retirer(iso, edition, chemin):
    """apaga o registro de « chemin » do seu diretório (os registros seguintes do mesmo setor são deslocados)"""
    with open(iso, "r+b") as f:
        z = g.Zone(f)
        v = z.v386 if edition == "i386" else g.Vue(f, 0)
        res, _ = g.trouver(v, chemin)
        if res is None:
            print(f"[pou] {edition} {chemin} : já ausente"); return
        pos, rec, ext, taille = res
        setor = pos // BLK * BLK
        dados = bytearray(v.lire(setor // BLK))
        off = pos - setor
        ln = dados[off]
        assert ln == rec[0] and not (rec[32] == 1 and rec[33] in (0, 1))
        novo = dados[:off] + dados[off + ln:] + b"\0" * ln
        v.ecrire(setor, bytes(novo))
        f.flush()
        assert g.trouver(v, chemin)[0] is None
        print(f"[pou] {edition} {chemin} : removido")


def main():
    iso, plano = sys.argv[1], json.load(open(sys.argv[2]))
    if plano.get("agrandir_mio"):
        g.agrandir(iso, plano["agrandir_mio"])
    # Escritas na zona livre (acima do fim atual do volume i386) não precisam de diário: o « annuler » restaura o
    # ponteiro do fim do volume (escrita registrada) e trunca a imagem; os blocos novos simplesmente deixam de ser usados.
    with open(iso, "rb") as f:
        z = g.Zone(f)
        debut = z.p3 * 512 + g.both32(80, z.v386.lire(16)) * BLK
    _noter = g.noter
    def noter_zone(f, pos, n):
        if pos >= debut:
            return
        _noter(f, pos, n)
    g.noter = noter_zone
    for ed, lista in plano.get("retirer", {}).items():
        for c in lista:
            retirer(iso, ed, c)
    n = 0
    for ed, chemin, local, modo in plano.get("poser", []):
        g.poser(iso, ed, chemin, local, int(modo, 8) if modo else None)
        n += 1
    print(f"[pou] {n} arquivos gravados ; {len(_memo)} conteúdos compartilhados entre edições")


if __name__ == "__main__":
    main()
