# SPDX-License-Identifier: GPL-2.0-or-later
"""Construction du dépôt : addons.xml valide, md5, zips reproductibles, versions."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import construire_depot as cd
import pytest
import secrets_check

RACINE = Path(__file__).resolve().parent.parent


def version_de(identifiant: str) -> str:
    """Version courante lue dans addon.xml : aucun numéro codé en dur dans les tests."""
    return cd.lire_addon(RACINE / identifiant)[1]


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    sortie = tmp_path_factory.mktemp("site")
    cd.construire(RACINE, sortie)
    return sortie


def test_addons_xml_est_valide_et_complet(site):
    racine = ElementTree.parse(site / "addons.xml").getroot()
    assert racine.tag == "addons"
    assert [a.get("id") for a in racine] == ["repository.kodileap", "service.kodileap"]
    for addon in racine:
        assert cd.MOTIF_VERSION.match(addon.get("version"))


def test_md5_correspond_a_addons_xml(site):
    attendu = hashlib.md5((site / "addons.xml").read_bytes()).hexdigest()
    assert (site / "addons.xml.md5").read_text(encoding="ascii") == attendu


def test_chaque_extension_a_son_zip_au_chemin_attendu_par_kodi(site):
    for addon in ElementTree.parse(site / "addons.xml").getroot():
        ident, version = addon.get("id"), addon.get("version")
        archive = site / ident / f"{ident}-{version}.zip"
        with zipfile.ZipFile(archive) as zf:
            noms = zf.namelist()
            assert f"{ident}/addon.xml" in noms
            assert all(n.startswith(ident + "/") for n in noms)
            dedans = ElementTree.fromstring(zf.read(f"{ident}/addon.xml"))
            assert dedans.get("version") == version
        assert not any("__pycache__" in n or n.endswith(".pyc") for n in noms)


def test_le_zip_du_service_contient_ce_que_kodi_charge(site):
    version = version_de("service.kodileap")
    with zipfile.ZipFile(site / "service.kodileap" / f"service.kodileap-{version}.zip") as zf:
        noms = set(zf.namelist())
    assert {
        "service.kodileap/service.py",
        "service.kodileap/resources/config.json",
        "service.kodileap/resources/lib/kodileap/moteur.py",
        "service.kodileap/resources/lib/kodileap/kodi_api.py",
    } <= noms


def test_empreintes_reproductibles(tmp_path):
    a = cd.construire(RACINE, tmp_path / "a")
    b = cd.construire(RACINE, tmp_path / "b")
    assert a == b


def test_l_empreinte_ignore_la_compression(tmp_path):
    # Même contenu, niveau de compression différent (la zlib de l'interpréteur peut changer) :
    # les octets du zip diffèrent, l'empreinte non.
    dossier = RACINE / "service.kodileap"
    e9 = cd.zipper(dossier, tmp_path / "n9.zip", niveau=9)
    e1 = cd.zipper(dossier, tmp_path / "n1.zip", niveau=0)
    assert (tmp_path / "n9.zip").read_bytes() != (tmp_path / "n1.zip").read_bytes()
    assert (
        e9 == e1 == cd.empreinte_zip(tmp_path / "n9.zip") == cd.empreinte_zip(tmp_path / "n1.zip")
    )


def test_l_empreinte_change_avec_un_octet_ou_un_nom():
    base = {"a/x": b"1", "a/y": b"2"}
    assert cd.empreinte(base) == cd.empreinte(dict(reversed(list(base.items()))))
    assert cd.empreinte(base) != cd.empreinte({"a/x": b"1", "a/y": b"3"})
    assert cd.empreinte(base) != cd.empreinte({"a/x": b"1", "a/z": b"2"})


def test_l_empreinte_du_manifeste_est_celle_du_zip_publie(site):
    manifeste = json.loads((site / "manifeste.json").read_text(encoding="utf-8"))
    for ident, infos in manifeste.items():
        archive = site / ident / f"{ident}-{infos['version']}.zip"
        assert cd.empreinte_zip(archive) == infos["empreinte"]


def test_manifeste_ecrit_et_pages_d_index(site):
    manifeste = json.loads((site / "manifeste.json").read_text(encoding="utf-8"))
    assert set(manifeste) == {"repository.kodileap", "service.kodileap"}
    # Index HTML : c'est lui que Kodi parcourt quand le boîtier ajoute la source web.
    assert 'href="repository.kodileap/"' in (site / "index.html").read_text(encoding="utf-8")
    page = (site / "repository.kodileap" / "index.html").read_text(encoding="utf-8")
    assert f'href="repository.kodileap-{version_de("repository.kodileap")}.zip"' in page
    assert (site / ".nojekyll").exists()


def test_repository_pointe_vers_les_pages_du_depot():
    addon = ElementTree.parse(RACINE / "repository.kodileap" / "addon.xml").getroot()
    dossier = addon.find("extension[@point='xbmc.addon.repository']/dir")
    base = cd.URL_PAR_DEFAUT
    assert base == "https://turing-autonomous-zone.github.io/kodi-leap-depot/"
    assert dossier.find("info").text == base + "addons.xml"
    assert dossier.find("checksum").text == base + "addons.xml.md5"
    assert dossier.find("datadir").text == base
    assert dossier.find("datadir").get("zip") == "true"


def test_url_base_remplace_l_adresse_partout(tmp_path):
    cd.construire(RACINE, tmp_path, "http://127.0.0.1:8099")
    assert cd.URL_PAR_DEFAUT not in (tmp_path / "addons.xml").read_text(encoding="utf-8")
    assert "http://127.0.0.1:8099/addons.xml.md5" in (tmp_path / "addons.xml").read_text(
        encoding="utf-8"
    )
    version = version_de("repository.kodileap")
    archive = tmp_path / "repository.kodileap" / f"repository.kodileap-{version}.zip"
    with zipfile.ZipFile(archive) as zf:
        assert "http://127.0.0.1:8099/" in zf.read("repository.kodileap/addon.xml").decode("utf-8")


def test_la_sortie_ne_contient_aucun_secret(site, tmp_path):
    fichiers = [str(p) for p in site.rglob("*") if p.is_file()]
    for archive in site.rglob("*.zip"):
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(tmp_path / archive.stem)
    fichiers += [str(p) for p in tmp_path.rglob("*") if p.is_file()]
    assert secrets_check.scanner_fichiers(site, fichiers) == []


# --- Versions ------------------------------------------------------------------------------------


def test_versions_valides_et_invalides():
    assert cd.version_tuple("1.10.2") > cd.version_tuple("1.9.9")
    for mauvaise in ("1.0", "v1.0.0", "1.0.0-beta", "", "1.0.x"):
        with pytest.raises(cd.ErreurConstruction):
            cd.version_tuple(mauvaise)


def manifeste(**versions):
    return {k: {"version": v[0], "empreinte": v[1]} for k, v in versions.items()}


def test_publication_avec_version_superieure_acceptee():
    nouveau = manifeste(a=("1.1.0", "n"))
    assert cd.comparer_au_publie(nouveau, manifeste(a=("1.0.9", "o"))) == []


def test_publication_identique_acceptee():
    assert cd.comparer_au_publie(manifeste(a=("1.0.0", "x")), manifeste(a=("1.0.0", "x"))) == []


def test_publication_sans_changement_de_version_mais_contenu_different_refusee():
    erreurs = cd.comparer_au_publie(manifeste(a=("1.0.0", "n")), manifeste(a=("1.0.0", "o")))
    assert len(erreurs) == 1
    assert "sans changer de version" in erreurs[0]


def test_publication_qui_recule_refusee():
    erreurs = cd.comparer_au_publie(manifeste(a=("1.0.0", "n")), manifeste(a=("1.2.0", "o")))
    assert "< publiée" in erreurs[0]


def test_nouvelle_extension_acceptee():
    assert cd.comparer_au_publie(manifeste(b=("1.0.0", "n")), manifeste(a=("1.0.0", "o"))) == []


def test_premier_deploiement_sans_manifeste_publie(tmp_path):
    assert cd.lire_publie(None) is None
    assert cd.lire_publie(str(tmp_path / "absent.json")) is None


def test_manifeste_publie_lu_depuis_un_fichier(tmp_path):
    (tmp_path / "m.json").write_text(
        '{"a": {"version": "1.0.0", "empreinte": "x"}}', encoding="utf-8"
    )
    assert cd.lire_publie(str(tmp_path / "m.json")) == {"a": {"version": "1.0.0", "empreinte": "x"}}
    (tmp_path / "abime.json").write_text("{", encoding="utf-8")
    with pytest.raises(cd.ErreurConstruction):
        cd.lire_publie(str(tmp_path / "abime.json"))


def test_cli_refuse_un_contenu_modifie_sans_nouvelle_version(tmp_path, capsys):
    sortie = tmp_path / "site"
    assert cd.main(["--sortie", str(sortie)]) == 0
    publie = json.loads((sortie / "manifeste.json").read_text(encoding="utf-8"))
    publie["service.kodileap"]["empreinte"] = "autre-contenu"
    (tmp_path / "publie.json").write_text(json.dumps(publie), encoding="utf-8")
    assert (
        cd.main(["--sortie", str(tmp_path / "s2"), "--publie", str(tmp_path / "publie.json")]) == 1
    )
    assert "sans changer de version" in capsys.readouterr().err


def test_cli_accepte_le_depot_deja_publie_a_l_identique(tmp_path):
    sortie = tmp_path / "site"
    assert cd.main(["--sortie", str(sortie)]) == 0
    assert (
        cd.main(["--sortie", str(tmp_path / "s2"), "--publie", str(sortie / "manifeste.json")]) == 0
    )


def test_addon_xml_invalide_est_refuse(tmp_path):
    dossier = tmp_path / "service.kodileap"
    dossier.mkdir()
    (dossier / "addon.xml").write_text("<addon id='autre' version='1.0.0'/>", encoding="utf-8")
    with pytest.raises(cd.ErreurConstruction, match="différent du dossier"):
        cd.lire_addon(dossier)
    (dossier / "addon.xml").write_text("pas du xml", encoding="utf-8")
    with pytest.raises(cd.ErreurConstruction, match="illisible"):
        cd.lire_addon(dossier)


def test_un_lien_symbolique_ou_un_fichier_cache_dans_une_extension_est_refuse(tmp_path):
    dossier = tmp_path / "ext"
    dossier.mkdir()
    (dossier / "addon.xml").write_text("<addon/>", encoding="utf-8")
    assert [p.name for p in cd.fichiers_a_zipper(dossier)] == ["addon.xml"]
    cible = tmp_path / "hors.txt"
    cible.write_text("hors de l'extension", encoding="utf-8")
    try:
        (dossier / "lien.txt").symlink_to(cible)
    except OSError:
        pytest.skip("liens symboliques indisponibles")
    with pytest.raises(cd.ErreurConstruction, match="lien symbolique"):
        cd.fichiers_a_zipper(dossier)
    (dossier / "lien.txt").unlink()
    (dossier / ".cache").write_text("x", encoding="utf-8")
    with pytest.raises(cd.ErreurConstruction, match="caché"):
        cd.fichiers_a_zipper(dossier)
