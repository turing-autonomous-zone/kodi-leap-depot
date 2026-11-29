#!/usr/bin/env bash
# Prépare, HORS du dépôt, les extensions tierces dont l'essai a besoin (le conteneur n'a pas de réseau) :
# la langue française et Trakt, tels que publiés par leurs auteurs. Rien de tout cela n'est commité.
# Usage : essai/preparer_tiers.sh DOSSIER_NEUF
set -Eeuo pipefail
dest="${1:?dossier de destination}"
mkdir -p "$dest/resource.language.fr_fr/resources" "$dest/script.trakt"
base=https://raw.githubusercontent.com/xbmc/repo-resources/omega/resource.language.fr_fr
for f in addon.xml resources/strings.po resources/langinfo.xml icon.png; do
	curl -fsSL "$base/$f" -o "$dest/resource.language.fr_fr/$f"
done
tmp="$(mktemp -d)"
git clone -q --depth 1 https://github.com/trakt/script.trakt "$tmp/script.trakt"
git -C "$tmp/script.trakt" archive HEAD | tar -x -C "$dest/script.trakt"
# Trakt dépend de script.module.dateutil : sur l'hôte on en fait un module d'essai à partir du paquet pip.
python3 - "$dest" <<'PY'
import sys
from pathlib import Path

import dateutil
import six

dest = Path(sys.argv[1]) / "script.module.dateutil"
lib = dest / "lib"
lib.mkdir(parents=True, exist_ok=True)
import shutil

shutil.copytree(Path(dateutil.__file__).parent, lib / "dateutil", dirs_exist_ok=True)
shutil.copy(six.__file__, lib / "six.py")
(dest / "addon.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<addon id="script.module.dateutil" name="dateutil (essai)" version="2.9.0" provider-name="essai">\n'
    '  <requires><import addon="xbmc.python" version="3.0.0"/></requires>\n'
    '  <extension point="xbmc.python.module" library="lib"/>\n'
    '  <extension point="xbmc.addon.metadata"><platform>all</platform>'
    '<summary lang="en_GB">module d\'essai</summary></extension>\n'
    "</addon>\n",
    encoding="utf-8",
)
PY
echo "extensions tierces prêtes dans $dest"
