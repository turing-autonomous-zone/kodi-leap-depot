#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Détecte les formats de jetons connus dans les fichiers suivis par git (ou les chemins donnés).

Usage :
  uv run --no-project --python 3.12 scripts/secrets_check.py scan [chemin ...]
Sans chemin : les fichiers suivis par git. Aucune valeur n'est jamais affichée : seuls le fichier
et le nom du motif sont écrits. Code de sortie : 0 = rien trouvé, 1 = fuite possible.
Bibliothèque standard uniquement ; Windows et Linux.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MOTIFS = {
    "jeton GitHub": r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b",
    "jeton GitHub fine-grained": r"\bgithub_pat_[A-Za-z0-9_]{50,}\b",
    "clé Anthropic": r"\bsk-ant-[A-Za-z0-9_-]{20,}\b",
    "clé AWS": r"\bAKIA[0-9A-Z]{16}\b",
    "jeton Slack": r"\bxox[abpr]-[A-Za-z0-9-]{10,}\b",
    "clé privée": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "secret en dur": (
        r"(?i)\b(password|passwd|secret|api_?key|token)\b\s*[:=]\s*['\"][^'\"\s]{12,}['\"]"
    ),
}
FICHIERS_INTERDITS = re.compile(r"(^|/)(\.env(\.[\w-]+)?|id_(rsa|ed25519|ecdsa|dsa)|\.netrc)$")
EXEMPTS = re.compile(r"\.example$|\.pub$")
TAILLE_MAX = 1_000_000


def scanner_texte(texte: str) -> list[str]:
    """Noms des motifs trouvés (jamais la valeur)."""
    return [nom for nom, motif in MOTIFS.items() if re.search(motif, texte)]


def scanner_fichiers(racine: Path, chemins: Iterable[str]) -> list[str]:
    trouvailles = []
    for rel in chemins:
        if EXEMPTS.search(rel):
            continue
        if FICHIERS_INTERDITS.search(rel.replace("\\", "/")):
            trouvailles.append(f"{rel} : fichier de secrets")
            continue
        chemin = racine / rel
        try:
            if not chemin.is_file() or chemin.stat().st_size > TAILLE_MAX:
                continue
            texte = chemin.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        trouvailles += [f"{rel} : {nom}" for nom in scanner_texte(texte)]
    return trouvailles


def fichiers_suivis(racine: Path) -> list[str]:
    sortie = subprocess.run(
        ["git", "-C", str(racine), "ls-files", "-z"], capture_output=True, check=True
    ).stdout.decode("utf-8")
    return [p for p in sortie.split("\0") if p]


def cmd_scan(args: argparse.Namespace) -> int:
    chemins = args.chemins or fichiers_suivis(ROOT)
    trouvailles = scanner_fichiers(ROOT, chemins)
    for t in trouvailles:
        print(f"FUITE POSSIBLE : {t}")
    if not trouvailles:
        print(f"scan de secrets : rien trouvé ({len(chemins)} fichiers)")
    return 1 if trouvailles else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    s = sub.add_parser(
        "scan", help="formats de jetons dans les fichiers suivis ou les chemins donnés"
    )
    s.add_argument("chemins", nargs="*")
    args = parser.parse_args(argv)
    return cmd_scan(args)


if __name__ == "__main__":
    sys.exit(main())
