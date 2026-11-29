# SPDX-License-Identifier: GPL-2.0-or-later
"""Détecteur de secrets : les faux jetons sont fabriqués à l'exécution, jamais écrits en clair."""

from __future__ import annotations

import secrets_check as sc


def test_detecte_les_formats_connus():
    faux = {
        "jeton GitHub": "ghp_" + "a" * 36,
        "clé AWS": "AKIA" + "A" * 16,
        "clé privée": "-----BEGIN " + "RSA PRIVATE KEY-----",
        "secret en dur": 'password = "' + "x" * 14 + '"',
    }
    for nom, texte in faux.items():
        assert nom in sc.scanner_texte(texte)


def test_texte_ordinaire_ne_declenche_rien():
    assert sc.scanner_texte("filecache.memorysize = 96\nversion 1.0.0\n") == []


def test_fichier_de_secrets_et_exemptions(tmp_path):
    (tmp_path / ".env").write_text("A=1", encoding="utf-8")
    (tmp_path / ".env.example").write_text("A=1", encoding="utf-8")
    trouve = sc.scanner_fichiers(tmp_path, [".env", ".env.example"])
    assert trouve == [".env : fichier de secrets"]


def test_commande_scan(tmp_path, capsys):
    propre = tmp_path / "propre.txt"
    propre.write_text("rien", encoding="utf-8")
    assert sc.main(["scan", str(propre)]) == 0
    sale = tmp_path / "sale.txt"
    sale.write_text("ghp_" + "b" * 40, encoding="utf-8")
    assert sc.main(["scan", str(sale)]) == 1
    sortie = capsys.readouterr().out
    assert "jeton GitHub" in sortie
    assert "b" * 10 not in sortie  # jamais la valeur


def test_le_depot_ne_contient_aucun_secret():
    assert sc.scanner_fichiers(sc.ROOT, sc.fichiers_suivis(sc.ROOT)) == []
