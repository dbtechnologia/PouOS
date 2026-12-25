# pouOS — système de construction (version 0.1 « Fondation »)

pouOS est un système d'exploitation de bureau libre basé sur FreeBSD, inspiré du
macOS moderne. Ce dépôt produit l'image ISO Live, qui sert aussi à installer
le système.

> **Résumé en portugais (pt-BR)** — Este projeto gera a ISO do pouOS (Live +
> instalador) a partir do FreeBSD. Execute `./build.sh amd64` como root numa
> máquina FreeBSD 15. O resultado roda em pendrive/cartão SD, dá boot em UEFI
> e BIOS Legacy, e instala no disco com `pou-install`.

## Construire

Il faut un hôte **FreeBSD 15 amd64**, en root, avec environ 30 Go libres et
une connexion Internet.

```sh
./build.sh amd64     # pouOS, UEFI + BIOS, bureau Plasma configuré façon pouOS
./build.sh i386      # pouOS Légère, BIOS, bureau Xfce + Plank (FreeBSD 14)
```

L'image est créée dans `/usr/local/pou-build/`. Pour l'écrire sur une clé USB
ou une carte SD :

```sh
dd if=pouos-0.1-amd64.iso of=/dev/da0 bs=1m conv=sync
```

Variables d'environnement : `POU_VERSION`, `REL_AMD64`, `REL_I386`,
`WORKDIR`, `MIRROR` (voir l'en-tête de `build.sh`).

### Construire depuis Linux (sans machine FreeBSD)

`build-linux.sh` produit la même ISO amd64 depuis Debian ou Ubuntu
(WSL2 compris), avec environ 40 Go libres :

```sh
sudo apt install xorriso libarchive-tools dosfstools mtools curl python3-pip \
     libglib2.0-bin shared-mime-info xfonts-utils desktop-file-utils libgtk-3-bin
sudo pip install --break-system-packages zstandard pyelftools
sudo ./build-linux.sh          # -> _build/pouos-0.1-amd64.iso
```

Ce que `pkg` ferait sur FreeBSD est reproduit par les outils de `tools/` :
résolution des dépendances (`resolve.py`), propriétaires des fichiers
(`owners.py`), utilisateurs et fichiers « sample » (`postinstall.py`),
index des modules du noyau (`kldxref.py`), table GPT hybride (`hybrid.py`).
Les bases `pwd.db` et `login.conf.db` sont créées au démarrage
(`rc.d/pou_dbs`).

### Construire sur macOS (Mojave 10.14 et plus)

`build-mac.sh` crée un volume « APFS sensible à la casse » avec les
propriétaires activés (FreeBSD a besoin des deux), puis lance
`build-linux.sh` dedans. Outils via MacPorts :

```sh
sudo port install xorriso libarchive dosfstools mtools curl python312 py312-pip \
     glib2 shared-mime-info mkfontscale mkfontdir desktop-file-utils
sudo port select --set python3 python312
sudo python3 -m pip install zstandard pyelftools
sudo ./build-mac.sh            # -> ISO copiée sur le Bureau
```

Pour tester sans clé USB :

```sh
qemu-system-x86_64 -m 4096 -smp 2 -cdrom _build/pouos-0.1-amd64.iso
```

## Ce que contient l'image

| Élément | Fichier | Rôle |
| --- | --- | --- |
| Détection du matériel | `usr/local/sbin/pou-detect` + `rc.d/pou_detect` | Au démarrage : GPU, mémoire, processeur, portable, Wi-Fi, BIOS/UEFI → pilotes, énergie, thème léger |
| Réglages de session | `usr/local/bin/pou-session-setup` | À la connexion : échelle selon la densité de l'écran, police Inter, disposition barre de menus + Dock |
| Canivete | `usr/local/bin/pou-canivete` | Ouvre un `.deb`, une AppImage, un `.exe`/`.msi` ou un paquet FreeBSD dans la bonne couche ; refuse proprement les apps macOS |
| Environnement Linux | `usr/local/sbin/pou-compat-setup` | Installe Debian dans `/compat/debian` pour le Linuxulator |
| Pare-feu | `etc/pf.conf` + `usr/local/sbin/pou-firewall` | Blocage en entrée, niveaux Normal / Strict / Furtif, services autorisés, anti force brute |
| Installateur | `usr/local/sbin/pou-install` | Effacer le disque, installer à côté de Windows ou partitionnement manuel ; ZFS ou UFS ; UEFI + BIOS |
| Langues | `overlay/login.conf.pou` | Classes fr, pt-BR, pt-PT, it, es, pl, de, ja, en |
| Durcissement | `etc/sysctl.conf`, `usr/local/etc/doas.conf` | Processus des autres utilisateurs invisibles, root verrouillé, doas |

## Arborescence

```
build.sh                 construction complète en 7 étapes
packages/common.txt      paquets des deux éditions
packages/amd64.txt       Plasma 6, pilotes NVIDIA, Steam
packages/i386.txt        Xfce, Plank, LightDM
overlay/common/          fichiers copiés tels quels dans l'image
overlay/plasma/          réglages propres à l'édition principale
overlay/xfce/            réglages propres à l'édition Légère
overlay/login.conf.pou   classes de langue
apps/                    applications natives : PixelLab, Directeur, Sinusoïdale (sources, compilation croisée, installation)
```

## Comment fonctionne le mode Live

La racine est l'ISO elle-même, en lecture seule (cd9660). Au démarrage,
`/etc/rc.initdiskless` (déclenché par `/etc/diskless`) recopie `/etc`, `/var`
et `/home` depuis `/conf/base/` vers des disques mémoire. L'image est hybride :
la table GPT et le code de démarrage BIOS sont écrits dans la zone système de
l'ISO, donc le même fichier démarre gravé ou copié sur clé.

## Limites connues de la 0.1

- Le bureau est KDE Plasma réglé pour ressembler au pouOS Shell. Le pouOS Shell
  (Qt/QML), Réglages et l'Installer graphique arrivent en 0.5.
- Le chiffrement du disque n'est pas encore proposé par `pou-install`.
- Les applications macOS ne fonctionnent pas. Canivete propose une alternative.
- Les noms de paquets suivent le dépôt FreeBSD ; un paquet absent est signalé
  et ignoré pendant la construction, sans arrêter le build.
- Rien n'a encore été testé sur du matériel réel : la 0.1 sert de base de
  travail.

## Licence

Scripts sous licence BSD-2-Clause, comme FreeBSD.
