#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Essai de bout en bout dans un vrai Kodi 21 sans écran (Xvfb), à lancer DANS le conteneur d'essai.

    docker build -t kodi-leap-essai essai/
    essai/preparer_tiers.sh TIERS                       # une fois, sur l'hôte (réseau)
    mkdir SORTIE && chmod 777 SORTIE
    docker run --rm -v "$PWD":/depot:ro -v TIERS:/tiers:ro -v SORTIE:/out kodi-leap-essai \
        python3 /depot/essai/essai_kodi.py

Déroulé : construit le dépôt, le sert sur 127.0.0.1 avec les extensions tierces (langue, Trakt),
installe repository.kodileap comme sur un boîtier, installe service.kodileap DEPUIS ce dépôt, attend
que la configuration soit appliquée, vérifie chaque réglage par JSON-RPC, redémarre Kodi
(idempotence) et prend des captures 1920x1080 dans /out. Code de sortie 0 si tout passe.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path
from xml.etree import ElementTree

DEPOT = Path(os.environ.get("DEPOT", "/depot"))
TIERS = Path(os.environ.get("TIERS", "/tiers"))
SORTIE = Path(os.environ.get("SORTIE", "/out"))
MEDIAS = Path(os.environ.get("MEDIAS", "/medias"))
HOME = Path.home()
KODI = HOME / ".kodi"
URL = "http://127.0.0.1:8099/"
ENV = dict(os.environ, DISPLAY=":1", LIBGL_ALWAYS_SOFTWARE="1")
ECHECS: list[str] = []

sys.path.insert(0, str(DEPOT / "scripts"))
import construire_depot  # noqa: E402


def etape(texte: str) -> None:
    print(f"\n== {texte}", flush=True)


def verifier(condition: bool, texte: str) -> None:
    print(("  ok   " if condition else "  ECHEC ") + texte, flush=True)
    if not condition:
        ECHECS.append(texte)


def rpc(methode: str, parametres: dict | None = None) -> dict:
    corps = json.dumps({"jsonrpc": "2.0", "id": 1, "method": methode, "params": parametres or {}})
    requete = urllib.request.Request(
        "http://127.0.0.1:8080/jsonrpc", corps.encode(), {"Content-Type": "application/json"}
    )
    return json.load(urllib.request.urlopen(requete, timeout=30))


def attendre(condition, delai: int, pas: float = 2.0) -> bool:
    fin = time.time() + delai
    while time.time() < fin:
        try:
            if condition():
                return True
        except Exception:  # Kodi pas encore prêt
            pass
        time.sleep(pas)
    return False


def lancer_kodi() -> None:
    subprocess.Popen(
        ["kodi", "--standalone"], env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    verifier(
        attendre(lambda: rpc("JSONRPC.Ping")["result"] == "pong", 120), "Kodi répond en JSON-RPC"
    )


def arreter_kodi() -> None:
    try:
        rpc("Application.Quit")
    except Exception:
        pass
    time.sleep(8)


def builtin(commande: str) -> None:
    rpc("Addons.ExecuteAddon", {"addonid": "script.essai", "params": [commande]})


def capture(nom: str, attente: int = 6) -> None:
    time.sleep(attente)
    subprocess.run(["import", "-window", "root", str(SORTIE / nom)], env=ENV, check=True)
    print(f"  capture {nom}", flush=True)


def version_installee(identifiant: str) -> str | None:
    reponse = rpc("Addons.GetAddonDetails", {"addonid": identifiant, "properties": ["version"]})
    return reponse.get("result", {}).get("addon", {}).get("version")


def reglage(identifiant: str):
    return rpc("Settings.GetSettingValue", {"setting": identifiant})["result"]["value"]


def decompresser(archive: Path, dest: Path) -> None:
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(dest)


def preparer_depot(site: Path) -> None:
    """Construit le dépôt puis ajoute les extensions tierces au dossier `omega/` (celui que lit
    repository.kodileap pour Kodi 21) et réécrit son addons.xml (+ md5)."""
    subprocess.run(
        [sys.executable, str(DEPOT / "scripts" / "construire_depot.py"), "--sortie", str(site),
         "--url-base", URL],
        check=True,
    )  # fmt: skip
    omega = site / "omega"
    morceaux = [(omega / "addons.xml").read_text(encoding="utf-8")]
    corps = morceaux[0].split("<addons>\n", 1)[1].rsplit("</addons>", 1)[0]
    for dossier in sorted(TIERS.iterdir()):
        ident, version, xml = construire_depot.lire_addon(dossier)
        construire_depot.zipper(dossier, omega / ident / f"{ident}-{version}.zip")
        corps += xml + "\n"
    addons = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addons>\n'
        + corps
        + "</addons>\n"
    )
    (omega / "addons.xml").write_text(addons, encoding="utf-8")
    import hashlib

    (omega / "addons.xml.md5").write_text(
        hashlib.md5(addons.encode()).hexdigest(), encoding="ascii"
    )


def installer_service(etat: Path) -> None:
    """Installe service.kodileap depuis le dépôt local, comme depuis le menu d'un boîtier."""
    builtin("UpdateAddonRepos")
    time.sleep(15)
    for _ in range(4):
        # Kodi 21 demande confirmation (« Extension requise ») : on répond Oui, comme l'utilisateur.
        builtin("InstallAddon(service.kodileap)")
        time.sleep(4)
        rpc("Input.Left")
        rpc("Input.Select")
        if attendre(etat.exists, 45, 3):
            break


def verifier_habillage(accueil: dict) -> None:
    """Réglages de l'habillage relus dans le fichier écrit par Kodi (identifiants en minuscules)."""
    fichier = KODI / "userdata" / "addon_data" / "skin.estuary" / "settings.xml"
    valeurs = {}
    if fichier.exists():
        valeurs = {
            s.get("id"): s.text for s in ElementTree.parse(fichier).getroot().iter("setting")
        }
    for nom in accueil["masquer"]:
        verifier(valeurs.get(nom.lower()) == "true", f"habillage : {nom} = vrai")
    for nom in accueil["afficher"]:
        verifier(valeurs.get(nom.lower(), "false") == "false", f"habillage : {nom} = faux")
    for nom, valeur in accueil["options"].items():
        verifier(valeurs.get(nom.lower()) == str(valeur).lower(), f"habillage : {nom} = {valeur}")


def releve(config: dict) -> None:
    """Écrit dans /out les identifiants présents dans ce Kodi (fixtures de tests/donnees)."""
    tous = {
        s["id"]: s for s in rpc("Settings.GetSettings", {"level": "expert"})["result"]["settings"]
    }
    version = rpc("Application.GetProperties", {"properties": ["version"]})["result"]["version"]
    reglages = {}
    for cle in config["reglages"]:
        fiche = tous.get(cle)
        verifier(fiche is not None, f"relevé : {cle} existe dans Kodi")
        if fiche:
            options = [o["value"] for o in fiche.get("options", [])] or None
            reglages[cle] = {"type": fiche["type"], "options": options}
    sortie = {"kodi": f"{version['major']}.{version['minor']}", "reglages": reglages}
    (SORTIE / "kodi_reglages.json").write_text(
        json.dumps(sortie, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )
    tout = {cle: fiche["type"] for cle, fiche in tous.items()}
    (SORTIE / "kodi_tous_reglages.json").write_text(
        json.dumps(
            {"kodi": sortie["kodi"], "reglages": dict(sorted(tout.items()))},
            indent=1,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    noms = set()
    for xml in Path("/usr/share/kodi/addons/skin.estuary/xml").glob("*.xml"):
        noms |= set(re.findall(r"Skin\.HasSetting\((\w+)\)", xml.read_text(encoding="utf-8")))
    (SORTIE / "estuary_reglages.json").write_text(
        json.dumps({"kodi": sortie["kodi"], "booleens": sorted(noms)}, indent=2) + "\n",
        encoding="utf-8",
    )


def lire_sous_titres(fichier: str, attente: int = 9) -> dict | None:
    """Joue `fichier` et relève l'état des sous-titres (JSON-RPC) ; arrête la lecture."""
    rpc("Player.Open", {"item": {"file": str(MEDIAS / fichier)}})
    time.sleep(attente)
    joueurs = rpc("Player.GetActivePlayers")["result"]
    verifier(bool(joueurs), f"{fichier} : lecture en cours")
    if not joueurs:
        return None
    proprietes = ["subtitleenabled", "currentsubtitle", "currentaudiostream"]
    etat = rpc(
        "Player.GetProperties", {"playerid": joueurs[0]["playerid"], "properties": proprietes}
    )
    etat = etat["result"]
    print(
        f"  {fichier} : audio={etat['currentaudiostream'].get('language')}"
        f" subtitleenabled={etat['subtitleenabled']}"
        f" currentsubtitle={etat['currentsubtitle'].get('language')}"
    )
    etat["joueur"] = joueurs[0]["playerid"]
    return etat


def arreter_lecture(etat: dict | None) -> None:
    if etat:
        rpc("Player.Stop", {"playerid": etat["joueur"]})
        time.sleep(3)


def essayer_sous_titres() -> None:
    """Règle des sous-titres en vraies lectures (vidéos de fabriquer_medias.sh, facultatif)."""
    if not MEDIAS.is_dir():
        print("  (pas de /medias : essai des sous-titres ignoré)")
        return
    cas = [
        ("vo.mkv", "VO : sous-titres français affichés", True, "fre"),
        ("fr.mkv", "audio français : sous-titres coupés", False, None),
        ("vo_en.mkv", "VO sans piste française : pas de sous-titre français", False, None),
        ("vo_ext.mkv", "VO, sous-titres français externes : affichés", True, "fre"),
    ]
    for fichier, texte, actif, langue in cas:
        etat = lire_sous_titres(fichier)
        if etat:
            verifier(etat["subtitleenabled"] is actif, f"{fichier} : {texte}")
            if langue:
                verifier(
                    etat["currentsubtitle"].get("language") == langue, f"{fichier} : piste {langue}"
                )
            if fichier == "vo_ext.mkv":  # seuls les sous-titres externes se dessinent dans le banc
                rpc("Player.Seek", {"playerid": etat["joueur"], "value": {"seconds": 5}})
                rpc("Player.PlayPause", {"playerid": etat["joueur"]})
                capture("08-soustitres-vo.png", 3)
        arreter_lecture(etat)
    # Preuve que le service agit : avec « aucun » comme langue de sous-titres, Kodi seul n'en
    # affiche pas en VO (constaté) ; le service doit quand même afficher la piste française.
    rpc("Settings.SetSettingValue", {"setting": "locale.subtitlelanguage", "value": "none"})
    etat = lire_sous_titres("vo.mkv")
    if etat:
        verifier(
            etat["subtitleenabled"] is True,
            "langue « aucun » : le service affiche la piste française",
        )
        verifier(etat["currentsubtitle"].get("language") == "fre", "langue « aucun » : piste fre")
    arreter_lecture(etat)
    rpc("Settings.SetSettingValue", {"setting": "locale.subtitlelanguage", "value": "French"})


def main() -> int:
    SORTIE.mkdir(parents=True, exist_ok=True)
    travail = Path(tempfile.mkdtemp())
    site = travail / "site"
    etape("Dépôt local")
    preparer_depot(site)
    subprocess.Popen(
        [sys.executable, "-m", "http.server", "8099", "--bind", "127.0.0.1", "-d", str(site)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )  # fmt: skip
    subprocess.Popen(
        ["Xvfb", ":1", "-screen", "0", "1920x1080x24"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )  # fmt: skip
    time.sleep(3)

    etape("Kodi neuf, comme à la première mise en route")
    (KODI / "userdata").mkdir(parents=True, exist_ok=True)
    (KODI / "userdata" / "guisettings.xml").write_text(
        '<settings version="2">\n'
        ' <setting id="services.webserver">true</setting>\n'
        ' <setting id="services.webserverport">8080</setting>\n'
        ' <setting id="services.webserverauthentication">false</setting>\n'
        ' <setting id="screensaver.mode"></setting>\n'
        "</settings>\n",
        encoding="utf-8",
    )
    (KODI / "addons").mkdir(parents=True, exist_ok=True)
    manifeste = json.loads((site / "manifeste.json").read_text(encoding="utf-8"))
    version = manifeste["racine"]["repository.kodileap"]["version"]
    # Boîtier déjà équipé : repository.kodileap 1.0.0 (un seul <dir>, la racine), tel que publié.
    ancien = (DEPOT / "essai" / "depot-1.0.0" / "repository.kodileap" / "addon.xml").read_text(
        encoding="utf-8"
    )
    (KODI / "addons" / "repository.kodileap").mkdir(parents=True, exist_ok=True)
    (KODI / "addons" / "repository.kodileap" / "addon.xml").write_text(
        ancien.replace(construire_depot.URL_PAR_DEFAUT, URL), encoding="utf-8"
    )
    depart = (
        ElementTree.parse(KODI / "addons" / "repository.kodileap" / "addon.xml")
        .getroot()
        .get("version")
    )
    shutil.copytree(
        DEPOT / "essai" / "script.essai", KODI / "addons" / "script.essai", dirs_exist_ok=True
    )
    lancer_kodi()
    for identifiant in ("repository.kodileap", "script.essai"):
        rpc("Addons.SetAddonEnabled", {"addonid": identifiant, "enabled": True})
    verifier(
        reglage("locale.language") == "resource.language.en_gb", "départ : interface en anglais"
    )
    builtin("ActivateWindow(home)")
    capture("01-accueil-avant.png")

    etape("Migration : repository.kodileap 1.0.0 (racine) reçoit la version avec <dir> par version")
    verifier(depart == "1.0.0", "départ : dépôt 1.0.0 installé (avant le premier démarrage)")
    builtin("UpdateAddonRepos")
    verifier(
        attendre(lambda: version_installee("repository.kodileap") == version, 120, 3),
        f"le dépôt passe en {version} depuis la racine",
    )
    time.sleep(5)
    journal = (KODI / "temp" / "kodi.log").read_text(encoding="utf-8", errors="ignore")
    verifier(
        "does not have any directory matching" not in journal, "Kodi 21.2 voit un <dir> valide"
    )
    builtin("UpdateAddonRepos")
    time.sleep(10)

    etape("Installation de service.kodileap depuis le dépôt (dossier omega/)")
    etat = KODI / "userdata" / "addon_data" / "service.kodileap" / "applique.json"
    installer_service(etat)
    verifier(etat.exists(), "configuration appliquée (applique.json écrit)")
    time.sleep(5)
    contenu = json.loads(etat.read_text(encoding="utf-8")) if etat.exists() else {}
    print("  état :", contenu)
    config = json.loads(
        (DEPOT / "service.kodileap" / "resources" / "config.json").read_text(encoding="utf-8")
    )
    verifier(
        contenu == {"version": config["version"], "restant": []},
        f"version {config['version']} appliquée, rien à retenter",
    )
    journal = (KODI / "temp" / "kodi.log").read_text(encoding="utf-8", errors="ignore")
    verifier(
        "pas encore pris en charge" not in journal, "Kodi 21.2 : version validée, pas de refus"
    )
    verifier(
        "n'est pas validée" not in journal and "hors liste d'autorisation" not in journal,
        "ni refus de version ni élément hors liste d'autorisation journalisé",
    )

    etape("Vérification réglage par réglage (JSON-RPC)")
    # Casse et espaces : Kodi ignore la casse d'un identifiant mais pas les espaces (d'où le
    # `strip().lower()` de moteur.valider).
    verifier(
        reglage("FILECACHE.MEMORYSIZE") == reglage("filecache.memorysize"), "casse ignorée par Kodi"
    )
    verifier(
        "error" in rpc("Settings.GetSettingValue", {"setting": " filecache.memorysize"}),
        "espaces non ignorés par Kodi",
    )

    for cle, attendu in config["reglages"].items():
        verifier(reglage(cle) == attendu, f"{cle} = {attendu!r}")
    for ext in config["extensions"]:
        details = rpc("Addons.GetAddonDetails", {"addonid": ext, "properties": ["enabled"]})
        verifier(
            details.get("result", {}).get("addon", {}).get("enabled") is True,
            f"extension {ext} active",
        )

    etape("Captures")
    builtin("ActivateWindow(home)")
    capture("02-accueil-apres.png", 8)
    builtin("ActivateWindow(playersettings,language)")
    capture("03-reglages-langue.png")
    builtin("ActivateWindow(home)")
    # La mise en cache est un réglage « avancé » : interface en niveau Expert (action du menu).
    rpc("Input.ExecuteAction", {"action": "settingslevelchange"})
    rpc("Input.ExecuteAction", {"action": "settingslevelchange"})
    time.sleep(2)
    builtin("ActivateWindow(servicesettings,filecache)")
    capture("04-reglages-cache.png")
    builtin("ActivateWindow(home)")
    builtin("ActivateWindow(addonbrowser,addons://user/xbmc.service,return)")
    time.sleep(4)
    rpc("Input.Down")
    rpc("Input.Select")
    capture("05-extension.png")
    rpc("Input.Back")  # ferme la fiche de l'extension
    time.sleep(2)
    builtin("ActivateWindow(home)")
    time.sleep(2)
    builtin("ActivateWindow(addonbrowser,addons://user/xbmc.addon.executable,return)")
    capture("06-extensions-programmes.png")

    etape("Sous-titres : seulement si l'audio n'est pas en français")
    builtin("ActivateWindow(home)")
    essayer_sous_titres()

    etape("Redémarrage : rien ne doit être réappliqué")
    arreter_kodi()
    lancer_kodi()
    time.sleep(25)
    journal = (KODI / "temp" / "kodi.log").read_text(encoding="utf-8", errors="ignore")
    verifier(
        f"[service.kodileap] configuration {config['version']} déjà appliquée" in journal,
        "2e démarrage : déjà appliquée",
    )
    for cle, attendu in config["reglages"].items():
        verifier(reglage(cle) == attendu, f"après redémarrage : {cle} = {attendu!r}")
    verifier_habillage(config["accueil"])
    releve(config)
    builtin("ActivateWindow(home)")
    capture("07-accueil-redemarre.png", 8)

    etape("Dépôt ignoré par un Kodi hors des bornes du <dir> (simulé : bornes 22.x)")
    arreter_kodi()
    fichier = KODI / "addons" / "repository.kodileap" / "addon.xml"
    texte = fichier.read_text(encoding="utf-8")
    verifier('minversion="21.0.0"' in texte, "bornes 21.0.0 à 21.99.99 dans le dépôt installé")
    fichier.write_text(
        texte.replace('minversion="21.0.0"', 'minversion="22.0.0"').replace(
            'maxversion="21.99.99"', 'maxversion="22.99.99"'
        ),
        encoding="utf-8",
    )
    lancer_kodi()
    time.sleep(10)
    builtin("UpdateAddonRepos")
    time.sleep(15)
    journal = (KODI / "temp" / "kodi.log").read_text(encoding="utf-8", errors="ignore")
    verifier(
        "does not have any directory matching" in journal,
        "Kodi 21.2 ignore un dépôt dont les <dir> visent la version 22",
    )
    arreter_kodi()
    print("\nÉCHECS :" if ECHECS else "\nTout est vert.", *ECHECS, sep="\n  ")
    return 1 if ECHECS else 0


if __name__ == "__main__":
    sys.exit(main())
