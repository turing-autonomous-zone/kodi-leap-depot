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


def ids(chemin):
    racine = ElementTree.parse(chemin).getroot()
    assert racine.tag == "addons"
    return [a.get("id") for a in racine]


def test_la_racine_ne_sert_que_le_depot_et_omega_sert_tout(site):
    # Racine : lue par les boîtiers en repository.kodileap 1.0.0 (seul <dir> = racine) pour migrer.
    assert ids(site / "addons.xml") == ["repository.kodileap"]
    assert ids(site / "omega" / "addons.xml") == ["repository.kodileap", "service.kodileap"]
    for chemin in (site / "addons.xml", site / "omega" / "addons.xml"):
        for addon in ElementTree.parse(chemin).getroot():
            assert cd.MOTIF_VERSION.match(addon.get("version"))


def test_md5_correspond_a_chaque_addons_xml(site):
    for base in (site, site / "omega"):
        attendu = hashlib.md5((base / "addons.xml").read_bytes()).hexdigest()
        assert (base / "addons.xml.md5").read_text(encoding="ascii") == attendu


def test_chaque_extension_a_son_zip_au_chemin_attendu_par_kodi(site):
    for base in (site, site / "omega"):
        for addon in ElementTree.parse(base / "addons.xml").getroot():
            ident, version = addon.get("id"), addon.get("version")
            archive = base / ident / f"{ident}-{version}.zip"
            with zipfile.ZipFile(archive) as zf:
                noms = zf.namelist()
                assert f"{ident}/addon.xml" in noms
                assert all(n.startswith(ident + "/") for n in noms)
                dedans = ElementTree.fromstring(zf.read(f"{ident}/addon.xml"))
                assert dedans.get("version") == version
            assert not any("__pycache__" in n or n.endswith(".pyc") for n in noms)


def test_le_service_n_est_pas_a_la_racine(site):
    assert not (site / "service.kodileap").exists()


def test_le_zip_du_service_contient_ce_que_kodi_charge(site):
    version = version_de("service.kodileap")
    archive = site / "omega" / "service.kodileap" / f"service.kodileap-{version}.zip"
    with zipfile.ZipFile(archive) as zf:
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
    for dossier, extensions in manifeste.items():
        base = site if dossier == "racine" else site / dossier
        for ident, infos in extensions.items():
            archive = base / ident / f"{ident}-{infos['version']}.zip"
            assert cd.empreinte_zip(archive) == infos["empreinte"]


def test_manifeste_ecrit_et_pages_d_index(site):
    manifeste = json.loads((site / "manifeste.json").read_text(encoding="utf-8"))
    assert set(manifeste) == {"racine", "omega"}
    assert set(manifeste["racine"]) == {"repository.kodileap"}
    assert set(manifeste["omega"]) == {"repository.kodileap", "service.kodileap"}
    assert manifeste["racine"] == {"repository.kodileap": manifeste["omega"]["repository.kodileap"]}
    # Index HTML : c'est lui que Kodi parcourt quand le boîtier ajoute la source web.
    index = (site / "index.html").read_text(encoding="utf-8")
    assert 'href="repository.kodileap/"' in index and 'href="omega/"' in index
    page = (site / "repository.kodileap" / "index.html").read_text(encoding="utf-8")
    assert f'href="repository.kodileap-{version_de("repository.kodileap")}.zip"' in page
    assert (site / ".nojekyll").exists()


def dirs_du_repository():
    addon = ElementTree.parse(RACINE / "repository.kodileap" / "addon.xml").getroot()
    return addon.findall("extension[@point='xbmc.addon.repository']/dir")


def test_repository_declare_un_dir_par_version_majeure_de_kodi():
    base = cd.URL_PAR_DEFAUT
    assert base == "https://turing-autonomous-zone.github.io/kodi-leap-depot/"
    dirs = dirs_du_repository()
    assert len(dirs) == len(cd.DOSSIERS_KODI) == 1
    d = dirs[0]
    assert (d.get("minversion"), d.get("maxversion")) == ("21.0.0", "21.99.99")
    assert d.find("info").text == base + "omega/addons.xml"
    assert d.find("info").get("compressed") == "false"
    assert d.find("checksum").text == base + "omega/addons.xml.md5"
    assert d.find("datadir").text == base + "omega/"
    assert d.find("datadir").get("zip") == "true"


def kodi_sert(version_xbmc_addon: str, d) -> bool:
    """Réplique la règle de Kodi (CRepository) : minversion <= xbmc.addon <= maxversion."""
    v = cd.version_tuple(version_xbmc_addon)
    return cd.version_tuple(d.get("minversion")) <= v <= cd.version_tuple(d.get("maxversion"))


def test_les_bornes_servent_kodi_21_et_ignorent_les_autres_versions():
    (d,) = dirs_du_repository()
    for servie in ("21.0.0", "21.2.0", "21.9.9"):
        assert kodi_sert(servie, d), servie
    for ignoree in ("20.5.0", "22.0.0", "22.90.701", "23.0.0"):
        assert not kodi_sert(ignoree, d), ignoree


def test_les_dir_declares_correspondent_a_la_publication():
    cd.verifier_dirs(RACINE)  # ne lève pas


def test_des_dir_incoherents_sont_refuses(tmp_path):
    copie = tmp_path / "repository.kodileap"
    copie.mkdir()
    texte = (RACINE / "repository.kodileap" / "addon.xml").read_text(encoding="utf-8")
    (copie / "addon.xml").write_text(texte.replace("21.99.99", "21.5.0"), encoding="utf-8")
    with pytest.raises(cd.ErreurConstruction, match="DOSSIERS_KODI"):
        cd.verifier_dirs(tmp_path)
    (copie / "addon.xml").write_text(
        texte.replace("omega/addons.xml.md5", "autre/addons.xml.md5"), encoding="utf-8"
    )
    with pytest.raises(cd.ErreurConstruction, match="incohérents"):
        cd.verifier_dirs(tmp_path)


def test_migration_le_depot_1_1_0_est_servi_a_la_racine_pour_les_boitiers_en_1_0_0(site):
    # Un boîtier en repository.kodileap 1.0.0 lit <racine>/addons.xml (+ .md5) et télécharge
    # <racine>/repository.kodileap/repository.kodileap-X.zip : le nouveau dépôt doit y être.
    addons = ElementTree.parse(site / "addons.xml").getroot()
    (depot,) = addons.findall("addon[@id='repository.kodileap']")
    assert cd.version_tuple(depot.get("version")) > (1, 0, 0)
    version = depot.get("version")
    assert (site / "repository.kodileap" / f"repository.kodileap-{version}.zip").is_file()
    assert (site / "addons.xml.md5").is_file()
    # ... et la version servie contient bien les <dir> par version de Kodi.
    assert depot.find("extension[@point='xbmc.addon.repository']/dir[@minversion]") is not None


def test_url_base_remplace_l_adresse_partout(tmp_path):
    cd.construire(RACINE, tmp_path, "http://127.0.0.1:8099")
    for chemin in (tmp_path / "addons.xml", tmp_path / "omega" / "addons.xml"):
        texte = chemin.read_text(encoding="utf-8")
        assert cd.URL_PAR_DEFAUT not in texte
        assert "http://127.0.0.1:8099/omega/addons.xml.md5" in texte
    version = version_de("repository.kodileap")
    archive = tmp_path / "repository.kodileap" / f"repository.kodileap-{version}.zip"
    with zipfile.ZipFile(archive) as zf:
        assert "http://127.0.0.1:8099/omega/" in zf.read("repository.kodileap/addon.xml").decode(
            "utf-8"
        )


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
    return {"omega": {k: {"version": v[0], "empreinte": v[1]} for k, v in versions.items()}}


def test_publication_avec_version_superieure_acceptee():
    nouveau = manifeste(a=("1.1.0", "n"))
    assert cd.comparer_au_publie(nouveau, manifeste(a=("1.0.9", "o"))) == []


def test_publication_identique_acceptee():
    assert cd.comparer_au_publie(manifeste(a=("1.0.0", "x")), manifeste(a=("1.0.0", "x"))) == []


def test_publication_sans_changement_de_version_mais_contenu_different_refusee():
    erreurs = cd.comparer_au_publie(manifeste(a=("1.0.0", "n")), manifeste(a=("1.0.0", "o")))
    assert len(erreurs) == 1
    assert "sans changer de version" in erreurs[0]
    assert erreurs[0].startswith("omega/a")


def test_publication_qui_recule_refusee():
    erreurs = cd.comparer_au_publie(manifeste(a=("1.0.0", "n")), manifeste(a=("1.2.0", "o")))
    assert "< publiée" in erreurs[0]


def test_nouvelle_extension_acceptee():
    assert cd.comparer_au_publie(manifeste(b=("1.0.0", "n")), manifeste(a=("1.0.0", "o"))) == []


def test_un_nouveau_dossier_de_version_est_accepte_et_compare_separement():
    publie = manifeste(service=("1.2.0", "x"))
    nouveau = {
        "omega": publie["omega"],
        "piers": {
            "service": {"version": "1.0.0", "empreinte": "autre"}
        },  # autre ligne, autre version
    }
    assert cd.comparer_au_publie(nouveau, publie) == []


def test_ancien_format_plat_converti_pour_la_premiere_publication_par_dossier(tmp_path):
    plat = {
        "repository.kodileap": {"version": "1.0.0", "empreinte": "r"},
        "service.kodileap": {"version": "1.1.0", "empreinte": "s"},
    }
    converti = cd.normaliser_publie(plat)
    assert converti == {
        "omega": plat,
        "racine": {"repository.kodileap": plat["repository.kodileap"]},
    }
    assert cd.normaliser_publie(converti) == converti
    # Le nouveau dépôt (repository 1.1.0, service 1.2.0) est accepté face à l'ancien format.
    nouveau = {
        "omega": {
            "repository.kodileap": {"version": "1.1.0", "empreinte": "r2"},
            "service.kodileap": {"version": "1.2.0", "empreinte": "s2"},
        },
        "racine": {"repository.kodileap": {"version": "1.1.0", "empreinte": "r2"}},
    }
    assert cd.comparer_au_publie(nouveau, plat) == []
    # ... mais un contenu modifié sans nouvelle version est toujours refusé.
    nouveau["omega"]["service.kodileap"] = {"version": "1.1.0", "empreinte": "autre"}
    assert len(cd.comparer_au_publie(nouveau, plat)) == 1


def test_premier_deploiement_sans_manifeste_publie(tmp_path):
    assert cd.lire_publie(None) is None
    assert cd.lire_publie(str(tmp_path / "absent.json")) is None


def test_manifeste_publie_lu_depuis_un_fichier(tmp_path):
    contenu = {"omega": {"a": {"version": "1.0.0", "empreinte": "x"}}}
    (tmp_path / "m.json").write_text(json.dumps(contenu), encoding="utf-8")
    assert cd.lire_publie(str(tmp_path / "m.json")) == contenu
    (tmp_path / "abime.json").write_text("{", encoding="utf-8")
    with pytest.raises(cd.ErreurConstruction):
        cd.lire_publie(str(tmp_path / "abime.json"))


def test_cli_refuse_un_contenu_modifie_sans_nouvelle_version(tmp_path, capsys):
    sortie = tmp_path / "site"
    assert cd.main(["--sortie", str(sortie)]) == 0
    publie = json.loads((sortie / "manifeste.json").read_text(encoding="utf-8"))
    publie["omega"]["service.kodileap"]["empreinte"] = "autre-contenu"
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
