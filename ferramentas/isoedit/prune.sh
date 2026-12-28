#!/bin/sh
# pouOS — retire de l'image Live ce qui ne sert qu'au développement.
# Usage : prune.sh RACINE
set -eu
R="$1"
avant=$(du -sm "$R" | cut -f1)

# En-têtes et bibliothèques statiques
rm -rf "$R/usr/local/include" "$R/usr/include"
find "$R/usr/local/lib" "$R/usr/lib" "$R/usr/lib32" -name '*.a' -type f -delete 2>/dev/null || true
rm -rf "$R/usr/local/lib/cmake" "$R/usr/local/lib/qt6/mkspecs" "$R/usr/local/share/aclocal"

# LLVM : Mesa n'a besoin que des bibliothèques partagées
if [ -d "$R/usr/local/llvm19" ]; then
  find "$R/usr/local/llvm19" -mindepth 1 -maxdepth 1 ! -name lib -exec rm -rf {} +
  find "$R/usr/local/llvm19/lib" -mindepth 1 ! -name '*.so*' ! -type d -delete
  find "$R/usr/local/llvm19/lib" -mindepth 1 -type d -empty -delete
fi

# GCC : Wine n'utilise que libgcc_s / libstdc++
if [ -d "$R/usr/local/lib/gcc14" ]; then
  rm -rf "$R/usr/local/libexec/gcc14" "$R/usr/local/lib/gcc14/gcc"
  find "$R/usr/local/bin" -name '*gcc14*' -o -name '*g++14*' -o -name 'cpp14' -o -name 'gfortran14' | xargs rm -f
fi
rm -rf "$R/usr/local/x86_64-portbld-freebsd"*

# Java (dépendance optionnelle de LibreOffice)
rm -rf "$R/usr/local/openjdk25"

# Documentation, exemples, tests Python
rm -rf "$R/usr/local/share/doc" "$R/usr/local/share/gtk-doc" "$R/usr/local/share/examples" \
       "$R/usr/local/share/man" "$R/usr/local/share/info" "$R/usr/share/doc" "$R/usr/share/examples"
rm -rf "$R"/usr/local/lib/python3*/test "$R"/usr/local/lib/python3*/idlelib "$R"/usr/local/lib/python3*/tkinter

apres=$(du -sm "$R" | cut -f1)
echo "[pou] allègement : ${avant} Mo -> ${apres} Mo"

# OCR : on ne garde que les langues de pouOS (tesseract-data en contient plus de 100)
if [ -d "$R/usr/local/share/tessdata" ]; then
  find "$R/usr/local/share/tessdata" -maxdepth 1 -name '*.traineddata' | while read -r f; do
    case "$(basename "$f" .traineddata)" in
      eng|fra|por|spa|ita|deu|pol|jpn|jpn_vert|osd|equ) ;;
      *) rm -f "$f" ;;
    esac
  done
fi
