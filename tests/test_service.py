# SPDX-License-Identifier: GPL-2.0-or-later
"""service.py chargé tel quel (runpy) avec de faux modules xbmc* : aucun vrai Kodi."""

from __future__ import annotations

import json
import runpy
import sys
import types
from pathlib import Path

import pytest
from conftest import FauxXbmc

SERVICE = Path(__file__).resolve().parent.parent / "service.kodileap" / "service.py"
CONFIG = {
    "version": 1,
    "extensions": ["script.trakt"],
    "reglages": {"filecache.memorysize": 96},
}


class Monde:
    """Les faux modules xbmc, xbmcaddon, xbmcgui et xbmcvfs, et ce qu'ils ont vu."""

    def __init__(self, tmp_path, config, reponses):
        self.faux = FauxXbmc({"filecache.memorysize": 20, "lookandfeel.skin": "skin.estuary"})
        self.faux.addons["script.trakt"] = True
        self.journal, self.notifications, self.attentes, self.joueurs = [], [], [], []
        self.reponses = iter(reponses)
        self.rpc = self.faux.executeJSONRPC
        self.dossier = tmp_path / "addon"
        self.profil = tmp_path / "profil"
        (self.dossier / "resources").mkdir(parents=True)
        contenu = config if isinstance(config, str) else json.dumps(config)
        (self.dossier / "resources" / "config.json").write_text(contenu, encoding="utf-8")
        monde = self

        class Monitor:
            def waitForAbort(self, secondes):  # noqa: N802
                monde.attentes.append(secondes)
                return next(monde.reponses, True)  # sans consigne : Kodi s'arrête

        class Player:
            def __init__(self):
                monde.joueurs.append(self)

        class Addon:
            def getAddonInfo(self, cle):  # noqa: N802
                return str({"path": monde.dossier, "profile": monde.profil}[cle])

        class Dialog:
            def notification(self, *arguments):
                monde.notifications.append(arguments)

        xbmc = types.ModuleType("xbmc")
        xbmc.LOGINFO, xbmc.LOGWARNING, xbmc.LOGERROR = 1, 2, 3
        xbmc.Monitor, xbmc.Player = Monitor, Player
        xbmc.log = lambda texte, niveau=1: self.journal.append((niveau, texte))
        xbmc.executeJSONRPC = lambda requete: self.rpc(requete)
        xbmc.getCondVisibility = self.faux.getCondVisibility
        xbmc.executebuiltin = self.faux.executebuiltin
        xbmcaddon = types.ModuleType("xbmcaddon")
        xbmcaddon.Addon = Addon
        xbmcgui = types.ModuleType("xbmcgui")
        xbmcgui.Dialog, xbmcgui.NOTIFICATION_INFO = Dialog, "info"
        xbmcvfs = types.ModuleType("xbmcvfs")
        xbmcvfs.translatePath = lambda chemin: chemin
        self.modules = {
            "xbmc": xbmc,
            "xbmcaddon": xbmcaddon,
            "xbmcgui": xbmcgui,
            "xbmcvfs": xbmcvfs,
        }

    def lancer(self, monkeypatch):
        for nom, module in self.modules.items():
            monkeypatch.setitem(sys.modules, nom, module)
        runpy.run_path(str(SERVICE), run_name="__main__")

    def textes(self, niveau=None):
        return [t for n, t in self.journal if niveau is None or n == niveau]


@pytest.fixture
def monde(tmp_path):
    def fabrique(config=CONFIG, reponses=(False,)):
        return Monde(tmp_path, config, reponses)

    return fabrique


def test_demarrage_normal_applique_notifie_puis_dort_sans_boucle(monde, monkeypatch):
    m = monde(reponses=[False, True])
    m.lancer(monkeypatch)
    assert m.attentes == [8, 3600]  # délai de démarrage, puis veille longue (aucun réveil court)
    assert m.faux.reglages["filecache.memorysize"] == 96
    assert json.loads((m.profil / "applique.json").read_text(encoding="utf-8")) == {
        "version": 1,
        "restant": [],
    }
    assert m.notifications == [("Kodi Leap", "Configuration 1 appliquée", "info", 5000, False)]
    assert len(m.joueurs) == 1  # l'écouteur existe avant la configuration


def test_arret_de_kodi_pendant_le_delai_n_applique_rien(monde, monkeypatch):
    m = monde(reponses=[True])
    m.lancer(monkeypatch)
    assert m.attentes[0] == 8
    assert m.faux.reglages["filecache.memorysize"] == 20
    assert not (m.profil / "applique.json").exists()
    assert m.notifications == []


def test_pas_de_notification_si_une_etape_echoue(monde, monkeypatch):
    m = monde(dict(CONFIG, extensions=["script.absente"]), reponses=[False, True])
    m.lancer(monkeypatch)
    assert m.notifications == []
    assert json.loads((m.profil / "applique.json").read_text(encoding="utf-8"))["restant"] == [
        "extension:script.absente"
    ]
    assert any("à retenter" in t for t in m.textes(2))


def test_configuration_deja_appliquee_ne_notifie_pas(monde, monkeypatch):
    m = monde(reponses=[False, True])
    m.lancer(monkeypatch)
    m.notifications.clear()
    m.reponses = iter([False, True])
    m.lancer(monkeypatch)
    assert m.notifications == []
    assert any("déjà appliquée" in t for t in m.textes())


@pytest.mark.parametrize("contenu", ["pas du json", '{"version": 0}', "[]"])
def test_configuration_invalide_est_ignoree_et_journalisee(monde, monkeypatch, contenu):
    m = monde(contenu, reponses=[True])
    m.lancer(monkeypatch)
    assert m.attentes == [3600]  # ni délai de démarrage ni application
    assert m.notifications == []
    assert not (m.profil / "applique.json").exists()
    assert any("configuration ignorée" in t for t in m.textes(3))
    assert m.faux.reglages["filecache.memorysize"] == 20


def test_une_exception_dans_onavstarted_ne_remonte_jamais(monde, monkeypatch):
    m = monde(reponses=[False, True])
    m.lancer(monkeypatch)
    ecouteur = m.joueurs[0]

    def casse(requete):
        raise RuntimeError("Kodi a répondu n'importe quoi")

    m.rpc = casse
    ecouteur.onAVStarted()  # ne doit lever aucune exception
    assert any("sous-titres : RuntimeError" in t for t in m.textes(2))


def test_onavstarted_regle_les_sous_titres(monde, monkeypatch):
    m = monde(reponses=[False, True])
    m.lancer(monkeypatch)
    m.journal.clear()
    m.joueurs[0].onAVStarted()  # audio anglais + piste française : activée
    assert m.faux.appels_lecteur == [{"playerid": 1, "subtitle": 0, "enable": True}]
    assert any("sous-titres actives" in t for t in m.textes(1))
    m.faux.appels_lecteur.clear()
    m.faux.joueurs = []  # plus de lecture : rien
    m.joueurs[0].onAVStarted()
    assert m.faux.appels_lecteur == []
