#!/usr/bin/env python3
"""Fusion idempotente des réglages et jetons dans plugin.video.umbrella/settings.xml."""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# Clés d'authentification à extraire/injecter localement (Option B - jamais sur Git)
CLES_TOKENS = (
    "realdebrid.",
    "rd.",
    "trakt.",
)


def est_cle_token(setting_id: str) -> bool:
    sid = setting_id.lower()
    return any(sid.startswith(prefix) or prefix.rstrip(".") in sid for prefix in CLES_TOKENS)


def extraire_tokens(source_xml: Path, dest_xml: Path) -> None:
    """Extrait uniquement les balises <setting> liées à Real-Debrid / Trakt vers un fichier local."""
    arbre = ET.parse(source_xml)
    racine = arbre.getroot()
    nouvelle_racine = ET.Element("settings", attrib=racine.attrib)

    compteur = 0
    for elem in racine.findall("setting"):
        sid = elem.get("id", "")
        valeur = (elem.text or "").strip()
        if est_cle_token(sid) and valeur:
            nouvelle_racine.append(elem)
            compteur += 1

    if compteur == 0:
        sys.exit("ERREUR : Aucun jeton Real-Debrid/Trakt trouvé dans le fichier source.")

    ET.indent(nouvelle_racine, space="    ")
    dest_xml.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(nouvelle_racine).write(dest_xml, encoding="utf-8", xml_declaration=True)
    print(f"OK : {compteur} paramètre(s) d'authentification extraits vers {dest_xml}")


def fusionner_settings(cible_xml: Path, patch_xml: Path, sortie_xml: Path) -> None:
    """Injecte les <setting> de patch_xml dans cible_xml sans perdre les autres réglages."""
    arbre_cible = ET.parse(cible_xml)
    racine_cible = arbre_cible.getroot()
    index_cible = {elem.get("id"): elem for elem in racine_cible.findall("setting") if elem.get("id")}

    arbre_patch = ET.parse(patch_xml)
    modifie = False

    for elem_patch in arbre_patch.getroot().findall("setting"):
        sid = elem_patch.get("id")
        if not sid:
            continue
        if sid in index_cible:
            existant = index_cible[sid]
            if (existant.text or "") != (elem_patch.text or "") or existant.attrib != elem_patch.attrib:
                existant.text = elem_patch.text
                existant.attrib.clear()
                existant.attrib.update(elem_patch.attrib)
                modifie = True
        else:
            racine_cible.append(elem_patch)
            modifie = True

    if not modifie:
        print("inchangé")
        return

    ET.indent(racine_cible, space="    ")
    arbre_cible.write(sortie_xml, encoding="utf-8", xml_declaration=True)
    print("modifié")


def main() -> None:
    if len(sys.argv) < 4:
        sys.exit(
            "Usage:\n"
            "  fusionner_umbrella.py extraire <settings_box.xml> <sauvegardes/tokens_rd.xml>\n"
            "  fusionner_umbrella.py fusionner <cible_box.xml> <patch.xml> <sortie.xml>"
        )
    cmd = sys.argv[1]
    if cmd == "extraire":
        extraire_tokens(Path(sys.argv[2]), Path(sys.argv[3]))
    elif cmd == "fusionner" and len(sys.argv) == 5:
        fusionner_settings(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        sys.exit("Arguments invalides.")


if __name__ == "__main__":
    main()
