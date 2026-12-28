#!/usr/bin/env python3
"""Équivalent minimal de kldxref(8) pour amd64 : génère linker.hints
pour un dossier de modules .ko (objets ELF relogeables).

Enregistre MDT_VERSION et MDT_MODULE, ce qui suffit au noyau pour
résoudre les dépendances entre modules et le chargement des firmwares.
"""
import os, struct, sys
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

MDT_MODULE, MDT_VERSION = 2, 3
LINKER_HINTS_VERSION = 1


def parse_ko(path):
    out = []
    with open(path, "rb") as fh:
        elf = ELFFile(fh)
        if elf["e_type"] != "ET_REL":
            return out
        symtab = elf.get_section_by_name(".symtab")
        sec_by_idx = {i: s for i, s in enumerate(elf.iter_sections())}
        # relocations par section cible : {sec_index: {offset: (symidx, addend)}}
        relocs = {}
        for s in elf.iter_sections():
            if isinstance(s, RelocationSection) and s.is_RELA():
                tgt = s["sh_info"]
                d = relocs.setdefault(tgt, {})
                for r in s.iter_relocations():
                    d[r["r_offset"]] = (r["r_info_sym"], r["r_addend"])

        def resolve(sec_idx, off):
            """Pointeur stocké à (section, offset) -> (section cible, offset)."""
            sym_idx, addend = relocs.get(sec_idx, {}).get(off, (None, 0))
            if sym_idx is None:
                return None
            sym = symtab.get_symbol(sym_idx)
            shndx = sym["st_shndx"]
            if not isinstance(shndx, int):
                return None
            return shndx, sym["st_value"] + addend

        def read(sec_idx, off, n):
            data = sec_by_idx[sec_idx].data()
            return data[off:off + n]

        def read_str(sec_idx, off):
            data = sec_by_idx[sec_idx].data()
            end = data.index(b"\0", off)
            return data[off:end].decode()

        set_sec = elf.get_section_by_name("set_modmetadata_set")
        if set_sec is None:
            return out
        set_idx = elf.get_section_index("set_modmetadata_set")
        for i in range(set_sec["sh_size"] // 8):
            md = resolve(set_idx, i * 8)
            if md is None:
                continue
            ms, mo = md
            md_version, md_type = struct.unpack("<ii", read(ms, mo, 8))
            cval = resolve(ms, mo + 16)
            if cval is None:
                continue
            name = read_str(*cval)
            if md_type == MDT_VERSION:
                data = resolve(ms, mo + 8)
                if data is None:
                    continue
                (ver,) = struct.unpack("<i", read(data[0], data[1], 4))
                out.append((MDT_VERSION, name, ver))
            elif md_type == MDT_MODULE:
                out.append((MDT_MODULE, name, None))
    return out


def main(moddir, outpath=None):
    recs = bytearray(struct.pack("<i", LINKER_HINTS_VERSION))
    count = 0
    for fn in sorted(os.listdir(moddir)):
        if not fn.endswith(".ko"):
            continue
        for mtype, name, ver in parse_ko(os.path.join(moddir, fn)):
            r = bytearray(struct.pack("<i", mtype))
            r += bytes([len(name)]) + name.encode()
            if mtype == MDT_VERSION:
                while len(r) % 4:
                    r += b"\0"
                r += struct.pack("<i", ver)
            r += bytes([len(fn)]) + fn.encode()
            while len(r) % 4:          # enregistrements alignés sur 4 octets
                r += b"\0"
            recs += struct.pack("<i", len(r)) + r
            count += 1
    with open(outpath or os.path.join(moddir, "linker.hints"), "wb") as f:
        f.write(recs)
    print(f"linker.hints : {count} enregistrements")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
