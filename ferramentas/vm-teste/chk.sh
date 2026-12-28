for c in bsdtar xorriso mkfs.fat mmd mcopy curl python3 glib-compile-schemas update-mime-database mkfontscale mkfontdir; do
  command -v "$c" >/dev/null 2>&1 || die "commande manquante : $c"
done
# Les paquets FreeBSD sont compressés en zstd : libarchive >= 3.3.3 nécessaire
bsdtar --version | grep -q zstd || die "bsdtar sans zstd ($(bsdtar --version)) : installez un libarchive récent."
python3 -c "import zstandard, elftools" 2>/dev/null || die "modules Python manquants : pip install zstandard pyelftools"
