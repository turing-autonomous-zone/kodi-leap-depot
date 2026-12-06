# SPDX-License-Identifier: GPL-2.0-or-later
"""Application de config.json : logique pure, sans aucun import de Kodi.

Python 3.8 minimum (Python embarqué de Kodi). Toute interaction avec Kodi passe par un objet `api`
(voir `Api`) ; les tests en fournissent une fausse, le service une vraie (`kodi_api.ApiKodi`).

Principes :
- une configuration porte un numéro `version` ; elle n'est appliquée que si ce numéro dépasse
  celui déjà appliqué (mémorisé dans le dossier de données de l'extension) ;
- chaque étape est indépendante et idempotente (lire, comparer, écrire seulement si différent) ;
- une étape qui échoue (réseau absent, par exemple) est retentée seule au démarrage suivant :
  les réglages réussis ne sont pas réécrits, donc un changement fait ensuite à la main est respecté.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

PRIS_EN_COMPTE = ("version", "kodi_majeures", "extensions", "reglages", "accueil")

# --- Ce que config.json a le droit de toucher : LISTES D'AUTORISATION --------------------------
# Tout ce qui n'est pas listé ici est refusé : une erreur (ou une modification malveillante)
# fusionnée sur main s'appliquerait sur tous les boîtiers, et une liste de refus oublie toujours
# un réglage. Identifiants relevés dans Kodi 21.2 (`tests/donnees/kodi_tous_reglages.json`) ;
# un test refuse chacun des 312 qui n'est pas ici. Kodi retrouve un réglage sans tenir compte de la
# casse (constaté au banc), mais pas des espaces : on compare donc `strip().lower()`.

# Réglages (JSON-RPC `Settings.SetSettingValue`), chacun avec sa raison.
REGLAGES_AUTORISES = frozenset(
    (
        # Langue et région : affichage seulement. `locale.language` désigne une extension de langue
        # (la seule extension qu'un réglage a le droit de désigner).
        "locale.language",
        "locale.country",
        "locale.use24hourclock",  # format d'affichage de l'heure
        "locale.shortdateformat",  # formats de date
        "locale.longdateformat",
        "locale.timeformat",
        "locale.temperatureunit",  # unités d'affichage
        "locale.speedunit",
        # Langues préférées de lecture (texte : nom de langue).
        "locale.audiolanguage",
        "locale.subtitlelanguage",
        # Cache vidéo (entiers) : taille de la mémoire tampon et débit de remplissage.
        "filecache.buffermode",
        "filecache.memorysize",
        "filecache.readfactor",
        "filecache.chunksize",
        # Pas de miniatures extraites ou générées (booléens) ; pas de flux RSS (booléen).
        "myvideos.extractthumb",
        "myvideos.extractchapterthumbs",
        "pictures.generatethumbs",
        "lookandfeel.enablerssfeeds",
    )
)

# Extensions que la configuration peut vérifier et activer (dépendances de service.kodileap).
EXTENSIONS_AUTORISEES = frozenset(("resource.language.fr_fr", "script.trakt", "repository.cocoscrapers", "repository.umbrella", "plugin.video.umbrella", "script.module.cocoscrapers"))

# Réglages booléens de l'habillage Estuary (`Skin.SetBool` / `Skin.Reset`) : l'accueil seulement.
# Clé en minuscules, valeur = nom d'origine dans Estuary. Aucun réglage ne désigne un script.
SKIN_AUTORISES = {
    nom.lower(): nom
    for nom in (
        "HomeMenuNoMovieButton",
        "HomeMenuNoTVShowButton",
        "HomeMenuNoMusicButton",
        "HomeMenuNoMusicVideoButton",
        "HomeMenuNoTVButton",
        "HomeMenuNoRadioButton",
        "HomeMenuNoGamesButton",
        "HomeMenuNoProgramsButton",
        "HomeMenuNoPicturesButton",
        "HomeMenuNoVideosButton",
        "HomeMenuNoFavButton",
        "HomeMenuNoWeatherButton",
        "home_no_categories_widget",
    )
}


def normaliser(identifiant):
    return identifiant.strip().lower()


# Bornes des VALEURS autorisées : un entier hors borne (cache vidéo de plusieurs Go sur 2 Go de RAM)
# ou un flux RSS remis en marche serait appliqué sur tous les boîtiers par une simple fusion.
BORNES_ENTIERES = {
    "filecache.buffermode": (0, 4),
    "filecache.memorysize": (0, 256),  # Mo
    "filecache.readfactor": (0, 1000),
    "filecache.chunksize": (4096, 1048576),  # octets
}
TAILLE_TEXTE_MAX = 64


def valeur_refusee(identifiant, valeur):
    """Message si la VALEUR d'un réglage autorisé sort des bornes, sinon None."""
    cle = normaliser(identifiant)
    if cle in BORNES_ENTIERES:
        bas, haut = BORNES_ENTIERES[cle]
        if isinstance(valeur, bool) or not isinstance(valeur, int) or not bas <= valeur <= haut:
            return "entier entre %d et %d attendu" % (bas, haut)
    if cle == "lookandfeel.enablerssfeeds" and valeur is not False:
        return "les flux RSS ne peuvent pas être activés"
    if isinstance(valeur, str) and (
        len(valeur) > TAILLE_TEXTE_MAX or any(ord(c) < 32 or ord(c) == 127 for c in valeur)
    ):
        return "texte court sans caractère de contrôle attendu"
    return None


class ConfigInvalide(ValueError):
    """config.json mal formé."""


class ErreurApi(Exception):
    """Kodi a refusé ou n'a pas pu exécuter une opération."""


class Api:
    """Ce que le moteur attend de Kodi : `kodi_api.ApiKodi` l'implémente, les tests aussi (faux)."""

    def reglage_lire(self, identifiant):
        raise NotImplementedError

    def reglage_ecrire(self, identifiant, valeur):
        raise NotImplementedError

    def extension_etat(self, identifiant):
        """'absente', 'desactivee' ou 'activee'."""
        raise NotImplementedError

    def extension_activer(self, identifiant):
        raise NotImplementedError

    def skin_courant(self):
        raise NotImplementedError

    def skin_lire(self, nom):
        raise NotImplementedError

    def skin_ecrire(self, nom, valeur):
        """Positionne (True) ou retire (False) un réglage booléen de l'habillage ; vérifie."""
        raise NotImplementedError


# --- Sous-titres ----------------------------------------------------------------------------------

CODES_FRANCAIS = ("fre", "fra", "fr")


def est_francais(langue):
    """Code de langue d'une piste (fre, fra, fr, FR, fr-FR...) : français ?"""
    code = (langue or "").strip().lower().replace("_", "-").split("-")[0]
    return code in CODES_FRANCAIS


def decider_sous_titres(langue_audio, sous_titres):
    """Règle « sous-titres seulement si l'audio n'est pas en français » (fonction pure).

    `sous_titres` : liste de pistes {'index': int, 'language': str}. Renvoie :
    - ('couper', None) si l'audio en cours est français ;
    - ('activer', index) sinon, s'il existe une piste de sous-titres française (la première) ;
    - None sinon : on ne touche à rien.
    """
    if est_francais(langue_audio):
        return ("couper", None)
    for piste in sous_titres:
        if est_francais(piste.get("language")):
            return ("activer", piste["index"])
    return None


# --- Version de Kodi ------------------------------------------------------------------------------


def majeure_kodi(texte):
    """Version majeure lue dans `System.BuildVersion`, ou None si illisible.

    Exemples : '21.2 (21.2.0) Git:20250330-abc', '22.0-ALPHA1 (22.0.0) Git:...', 'v21.0', '21'.
    """
    trouve = re.match(r"\s*[vV]?(\d{1,3})(?=[.\-\s(]|$)", texte or "")
    return int(trouve.group(1)) if trouve else None


def decider_version(majeures_validees, texte_version):
    """(autorise, majeure) : la configuration n'est appliquée que sur une majeure validée.

    Une version illisible est refusée (majeure None) : dans le doute, on ne touche à rien.
    """
    majeure = majeure_kodi(texte_version)
    return (majeure in majeures_validees if majeure is not None else False), majeure


def deja_signale(chemin, majeure):
    """Le refus de cette majeure a-t-il déjà été notifié à l'écran ? (une seule fois)"""
    try:
        return json.loads(Path(chemin).read_text(encoding="utf-8")).get("majeure") == majeure
    except (OSError, ValueError, AttributeError):
        return False


def memoriser_signalement(chemin, majeure):
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps({"majeure": majeure}), encoding="utf-8")


# --- Configuration --------------------------------------------------------------------------------


def _liste_de_textes(valeur, nom):
    if not isinstance(valeur, list) or not all(isinstance(v, str) and v for v in valeur):
        raise ConfigInvalide("%s : liste de textes non vides attendue" % nom)
    return list(valeur)


def _habillage(noms, contexte, refuser, refuses):
    """Noms d'habillage autorisés (nom d'origine d'Estuary) ; les autres : erreur ou refus listé."""
    sortie = []
    for brut in noms:
        nom = SKIN_AUTORISES.get(normaliser(brut))
        if nom is None:
            if refuser:
                raise ConfigInvalide("%s.%s : réglage d'habillage non autorisé" % (contexte, brut))
            refuses.append("habillage:" + brut)
        elif nom not in sortie:
            sortie.append(nom)
    return sortie


def reglage_refuse(identifiant):
    """Vrai si ce réglage n'est pas dans la liste d'autorisation (casse et espaces ignorés)."""
    return normaliser(identifiant) not in REGLAGES_AUTORISES


def valider(config, refuser=True):
    """Contrôle la forme de la configuration et la renvoie normalisée (clés inconnues refusées).

    Un réglage, une extension ou un réglage d'habillage hors liste d'autorisation fait échouer la
    validation (`refuser=True` : construction du dépôt, CI) ; avec `refuser=False` (boîtier) il est
    retiré et listé dans `config['refuses']`. Identifiants normalisés (`strip().lower()`,
    nom d'origine pour l'habillage) : c'est ce qui part vers Kodi.
    """
    if not isinstance(config, dict):
        raise ConfigInvalide("la configuration doit être un objet JSON")
    inconnues = sorted(set(config) - set(PRIS_EN_COMPTE))
    if inconnues:
        raise ConfigInvalide("clés inconnues : %s" % ", ".join(inconnues))
    version = config.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ConfigInvalide("version : entier >= 1 attendu")
    majeures = config.get("kodi_majeures")
    if (
        not isinstance(majeures, list)
        or not majeures
        or not all(isinstance(m, int) and not isinstance(m, bool) and m >= 1 for m in majeures)
    ):
        raise ConfigInvalide("kodi_majeures : liste non vide d'entiers >= 1 attendue")
    refuses = []
    extensions = []
    for brute in _liste_de_textes(config.get("extensions", []), "extensions"):
        ext = normaliser(brute)
        if ext not in EXTENSIONS_AUTORISEES:
            if refuser:
                raise ConfigInvalide("extensions.%s : extension non autorisée" % brute)
            refuses.append("extension:" + brute)
        elif ext not in extensions:
            extensions.append(ext)
    reglages = config.get("reglages", {})
    if not isinstance(reglages, dict):
        raise ConfigInvalide("reglages : objet attendu")
    autorises = {}
    for cle, valeur in reglages.items():
        if not isinstance(cle, str) or "." not in cle:
            raise ConfigInvalide("reglages : identifiant invalide %r" % (cle,))
        if not isinstance(valeur, (bool, int, str, list)):
            raise ConfigInvalide("reglages.%s : booléen, entier, texte ou liste attendu" % cle)
        if reglage_refuse(cle):
            if refuser:
                raise ConfigInvalide(
                    "reglages.%s : réglage non autorisé (liste d'autorisation)" % cle
                )
            refuses.append(cle)
            continue
        motif = valeur_refusee(cle, valeur)
        if motif:
            if refuser:
                raise ConfigInvalide("reglages.%s : valeur refusée : %s" % (cle, motif))
            refuses.append(cle)
            continue
        identifiant = normaliser(cle)
        if identifiant in autorises:
            raise ConfigInvalide("reglages.%s : réglage en double (casse ignorée)" % cle)
        autorises[identifiant] = valeur
    accueil = config.get("accueil", {})
    if not isinstance(accueil, dict):
        raise ConfigInvalide("accueil : objet attendu")
    sortie_accueil = {}
    if accueil:
        inconnues = sorted(set(accueil) - {"skin", "masquer", "afficher", "options"})
        if inconnues:
            raise ConfigInvalide("accueil : clés inconnues : %s" % ", ".join(inconnues))
        skin = accueil.get("skin", "skin.estuary")
        if not isinstance(skin, str) or not skin:
            raise ConfigInvalide("accueil.skin : texte attendu")
        masquer = _habillage(
            _liste_de_textes(accueil.get("masquer", []), "accueil.masquer"),
            "accueil.masquer",
            refuser,
            refuses,
        )
        afficher = _habillage(
            _liste_de_textes(accueil.get("afficher", []), "accueil.afficher"),
            "accueil.afficher",
            refuser,
            refuses,
        )
        options_brutes = accueil.get("options", {})
        if not isinstance(options_brutes, dict) or not all(
            isinstance(v, bool) for v in options_brutes.values()
        ):
            raise ConfigInvalide("accueil.options : objet {nom: booléen} attendu")
        options = {}
        for brut, valeur in options_brutes.items():
            for nom in _habillage([brut], "accueil.options", refuser, refuses):
                options[nom] = valeur
        commun = set(masquer) & set(afficher)
        if commun:
            raise ConfigInvalide(
                "accueil : à la fois masqué et affiché : %s" % ", ".join(sorted(commun))
            )
        sortie_accueil = {
            "skin": skin,
            "masquer": masquer,
            "afficher": afficher,
            "options": options,
        }
    return {
        "version": version,
        "kodi_majeures": list(majeures),
        "extensions": extensions,
        "reglages": autorises,
        "accueil": sortie_accueil,
        "refuses": refuses,
    }


def charger_config(chemin, refuser=True):
    try:
        brut = json.loads(Path(chemin).read_text(encoding="utf-8"))
    except (OSError, ValueError) as erreur:
        raise ConfigInvalide("config.json illisible : %s" % erreur.__class__.__name__) from None
    return valider(brut, refuser)


# --- État appliqué --------------------------------------------------------------------------------


def lire_etat(chemin):
    """{'version': int, 'restant': [ids]} ; un fichier absent ou abîmé vaut « rien d'appliqué »."""
    try:
        brut = json.loads(Path(chemin).read_text(encoding="utf-8"))
        version = int(brut["version"])
        restant = [str(i) for i in brut.get("restant", [])]
    except (OSError, ValueError, KeyError, TypeError):
        return {"version": 0, "restant": []}
    return {"version": version, "restant": restant}


def ecrire_etat(chemin, version, restant):
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_name(chemin.name + ".tmp")
    temporaire.write_text(json.dumps({"version": version, "restant": restant}), encoding="utf-8")
    temporaire.replace(chemin)


# --- Plan et exécution ----------------------------------------------------------------------------


def plan(config):
    """Étapes dans l'ordre : extensions (la langue d'abord), réglages, habillage."""
    etapes = []
    for ext in config["extensions"]:
        etapes.append(("extension:" + ext, "extension", ext, None))
    for cle, valeur in config["reglages"].items():
        etapes.append(("reglage:" + cle, "reglage", cle, valeur))
    accueil = config["accueil"]
    if accueil:
        for nom in accueil["masquer"]:
            etapes.append(("skin:" + nom, "skin", nom, True))
        for nom in accueil["afficher"]:
            etapes.append(("skin:" + nom, "skin", nom, False))
        for nom, valeur in accueil["options"].items():
            etapes.append(("skin:" + nom, "skin", nom, valeur))
    return etapes


def _etape_extension(api, identifiant):
    # Les extensions sont des dépendances de service.kodileap (addon.xml) : Kodi les installe
    # avec lui. Le service ne lance jamais InstallAddon : Kodi 21 pose alors une question à l'écran
    # (« Extension requise », constaté), inacceptable à chaque démarrage. Extension absente :
    # étape en échec, retentée au démarrage suivant.
    etat = api.extension_etat(identifiant)
    if etat == "absente":
        raise ErreurApi(
            "extension %s absente (dépendance de service.kodileap non installée)" % identifiant
        )
    if etat == "desactivee":
        api.extension_activer(identifiant)
        etat = api.extension_etat(identifiant)
    if etat != "activee":
        raise ErreurApi("extension %s non activée (état : %s)" % (identifiant, etat))


def _etape_reglage(api, identifiant, valeur):
    if api.reglage_lire(identifiant) != valeur:
        api.reglage_ecrire(identifiant, valeur)


def _etape_skin(api, config, nom, valeur):
    skin = config["accueil"]["skin"]
    courant = api.skin_courant()
    if courant != skin:
        # Un autre habillage est actif : ses réglages ne sont pas ceux d'Estuary, on n'y touche pas.
        return "habillage %s actif au lieu de %s : ignoré" % (courant, skin)
    if api.skin_lire(nom) != valeur:
        api.skin_ecrire(nom, valeur)
    return None


def executer(etape, api, config):
    """Exécute une étape ; renvoie (ok, message). Une étape en échec n'arrête pas les suivantes."""
    identifiant, genre, nom, valeur = etape
    try:
        if genre == "extension":
            _etape_extension(api, nom)
        elif genre == "reglage":
            _etape_reglage(api, nom, valeur)
        else:
            note = _etape_skin(api, config, nom, valeur)
            if note:
                return True, note
    except ErreurApi as erreur:
        return False, str(erreur)
    except Exception as erreur:  # une étape ne doit jamais faire tomber le service
        return False, "%s : %s" % (erreur.__class__.__name__, erreur)
    return True, ""


def appliquer(config, api, chemin_etat, journal=None):
    """Applique ce qui reste à faire ; renvoie {'appliquee': bool, 'echecs': [...], 'version': n}.

    `journal(texte)` reçoit une ligne par étape en échec ou ignorée.
    """
    journal = journal or (lambda texte: None)
    etat = lire_etat(chemin_etat)
    etapes = plan(config)
    if config["version"] > etat["version"]:
        a_faire = etapes
    elif config["version"] == etat["version"] and etat["restant"]:
        a_faire = [e for e in etapes if e[0] in set(etat["restant"])]
    else:
        return {"appliquee": False, "echecs": [], "version": etat["version"]}
    echecs = []
    for etape in a_faire:
        ok, message = executer(etape, api, config)
        if not ok:
            echecs.append(etape[0])
            journal("échec %s : %s" % (etape[0], message))
        elif message:
            journal("%s : %s" % (etape[0], message))
    ecrire_etat(chemin_etat, config["version"], echecs)
    return {"appliquee": True, "echecs": echecs, "version": config["version"]}
