"""Tests de la detection des launchers (v0.4).

Tout est teste avec de faux fichiers et un faux registre : aucun vrai launcher
n'est necessaire, et aucun jeu n'est lance.
"""

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import game_launchers as gl  # noqa: E402


def fake_registry(data):
    """Faux registre : {(racine, cle): [(nom, {valeurs})]}."""

    def registry(root, subkey):
        return data.get((root, subkey), [])

    return registry


class TempFolderCase(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.base = Path(self._folder.name)

    def make_dir(self, *parts):
        folder = self.base.joinpath(*parts)
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def make_file(self, *parts, text=""):
        file = self.base.joinpath(*parts)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        return file


class EpicTests(TempFolderCase):
    def item(self, name, **changes):
        data = {
            "DisplayName": name,
            "AppName": name.replace(" ", ""),
            "CatalogNamespace": "ns",
            "CatalogItemId": "item1",
            "InstallLocation": str(self.make_dir("jeux", name)),
            "AppCategories": ["public", "games", "applications"],
        }
        data.update(changes)
        return json.dumps(data)

    def test_jeu_valide_et_adresse_de_lancement(self):
        self.make_file("m", "a.item", text=self.item("Fortnite", CatalogNamespace="fn", CatalogItemId="abc"))
        jeux = gl.find_epic_games(self.base / "m")
        self.assertEqual(len(jeux), 1)
        self.assertEqual(jeux[0]["name"], "Fortnite")
        self.assertEqual(jeux[0]["source"], "Epic Games")
        self.assertEqual(
            jeux[0]["path"],
            "com.epicgames.launcher://apps/fn%3Aabc%3AFortnite?action=launch&silent=true",
        )

    def test_ignore_dlc_incomplet_moteur_et_dossier_absent(self):
        self.make_file("m", "dlc.item", text=self.item("Extra", MainGameAppName="AutreJeu"))
        self.make_file("m", "inc.item", text=self.item("Pas fini", bIsIncompleteInstall=True))
        self.make_file("m", "moteur.item", text=self.item("Moteur", AppCategories=["public", "applications"]))
        self.make_file("m", "fantome.item", text=self.item("Fantome", InstallLocation=str(self.base / "nexiste_pas")))
        self.make_file("m", "casse.item", text="{ pas du json")
        self.make_file("m", "ok.item", text=self.item("Bon Jeu"))
        jeux = gl.find_epic_games(self.base / "m")
        self.assertEqual([j["name"] for j in jeux], ["Bon Jeu"])

    def test_dossier_absent(self):
        self.assertEqual(gl.find_epic_games(self.base / "rien"), [])


class UbisoftTests(TempFolderCase):
    def test_jeu_installe_avec_son_nom(self):
        dossier = self.make_dir("Ubisoft", "Far Cry 6")
        registre = fake_registry({
            ("HKLM", r"SOFTWARE\WOW6432Node\Ubisoft\Launcher\Installs"): [("5266", {"InstallDir": str(dossier)})],
            ("HKLM", r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"): [
                ("Uplay Install 5266", {"DisplayName": "Far Cry 6"}),
            ],
        })
        jeux = gl.find_ubisoft_games(registre)
        self.assertEqual(jeux, [gl.make_game("Far Cry 6", "uplay://launch/5266/0", "Ubisoft Connect")])

    def test_nom_de_secours_et_dossier_absent(self):
        dossier = self.make_dir("Ubisoft", "The Crew")
        registre = fake_registry({
            ("HKLM", r"SOFTWARE\WOW6432Node\Ubisoft\Launcher\Installs"): [
                ("1", {"InstallDir": str(dossier) + "\\"}),
                ("2", {"InstallDir": str(self.base / "absent")}),
                ("Autre", {"InstallDir": str(dossier)}),
            ],
        })
        jeux = gl.find_ubisoft_games(registre)
        self.assertEqual([j["name"] for j in jeux], ["The Crew"])

    def test_registre_vide(self):
        self.assertEqual(gl.find_ubisoft_games(fake_registry({})), [])


class GogTests(TempFolderCase):
    def test_jeu_gog_avec_arguments(self):
        exe = self.make_file("GOG Games", "Witcher", "witcher3.exe")
        registre = fake_registry({
            ("HKLM", r"SOFTWARE\WOW6432Node\GOG.com\Games"): [
                ("1", {"gameName": "The Witcher 3", "exe": str(exe), "launchParam": "-windowed"}),
                ("2", {"gameName": "Sans exe", "exe": str(self.base / "absent.exe")}),
                ("3", {"exe": str(exe)}),
            ],
        })
        jeux = gl.find_gog_games(registre)
        self.assertEqual(len(jeux), 1)
        self.assertEqual((jeux[0]["name"], jeux[0]["args"], jeux[0]["source"]), ("The Witcher 3", "-windowed", "GOG"))


class BattleNetTests(TempFolderCase):
    def uninstall(self, entries):
        return fake_registry({("HKLM", r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"): entries})

    def test_hearthstone_et_filtres(self):
        hs = self.make_dir("G", "Hearthstone")
        registre = self.uninstall([
            ("Hearthstone", {"DisplayName": "Hearthstone", "Publisher": "Blizzard Entertainment", "InstallLocation": str(hs)}),
            ("Battle.net", {"DisplayName": "Battle.net", "Publisher": "Blizzard Entertainment", "InstallLocation": str(hs)}),
            ("Inconnu", {"DisplayName": "Jeu Blizzard Inconnu", "Publisher": "Blizzard Entertainment", "InstallLocation": str(hs)}),
            ("Autre", {"DisplayName": "Hearthstone Fan", "Publisher": "Quelquun", "InstallLocation": str(hs)}),
            ("Absent", {"DisplayName": "Overwatch 2", "Publisher": "Blizzard Entertainment", "InstallLocation": str(self.base / "non")}),
        ])
        jeux = gl.find_battlenet_games(registre)
        self.assertEqual(jeux, [gl.make_game("Hearthstone", "battlenet://WTCG", "Battle.net")])

    def test_le_nom_le_plus_long_l_emporte(self):
        self.assertEqual(gl.battlenet_code("StarCraft II"), "S2")
        self.assertEqual(gl.battlenet_code("StarCraft Remastered"), "S1")
        self.assertEqual(gl.battlenet_code("Overwatch 2"), "Pro")
        self.assertIsNone(gl.battlenet_code("Truc"))


class RiotTests(TempFolderCase):
    def setUp(self):
        super().setUp()
        self.client = self.make_file("Riot Client", "RiotClientServices.exe")
        self.installs = self.make_file("RiotClientInstalls.json", text=json.dumps({"rc_default": str(self.client)}))
        self.metadata = self.base / "Metadata"

    def product(self, product, install):
        self.make_file(
            "Metadata", f"{product}.live", f"{product}.live.product_settings.yaml",
            text=f'locale_data:\n  default: "fr_FR"\nproduct_install_full_path: "{install}"\nlocale: "fr_FR"\n',
        )

    def test_jeux_riot_avec_arguments(self):
        self.product("valorant", self.make_dir("Riot Games", "VALORANT"))
        self.product("league_of_legends", self.make_dir("Riot Games", "LoL"))
        self.product("teamfighttactics", self.make_dir("Riot Games", "TFT"))
        jeux = gl.find_riot_games(self.metadata, self.installs)
        self.assertEqual([j["name"] for j in jeux], ["League of Legends", "VALORANT"])
        self.assertEqual(jeux[1]["args"], "--launch-product=valorant --launch-patchline=live")
        self.assertTrue(jeux[1]["path"].endswith("RiotClientServices.exe"))

    def test_produit_desinstalle_ignore(self):
        self.product("valorant", self.base / "dossier_disparu")
        self.assertEqual(gl.find_riot_games(self.metadata, self.installs), [])

    def test_sans_client_riot(self):
        self.product("valorant", self.make_dir("V"))
        self.client.unlink()
        sans_json = self.base / "pas_de_json.json"
        sans_client = self.base / "client_absent.exe"
        self.assertEqual(gl.find_riot_games(self.metadata, sans_json, sans_client), [])


class XboxTests(TempFolderCase):
    MANIFEST = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10">\n'
        '  <Identity Name="Microsoft.4297127D64EC6" Publisher="CN=Microsoft Corporation, O=Microsoft '
        'Corporation, L=Redmond, S=Washington, C=US" Version="2.6.2.0" ProcessorArchitecture="x64" />\n'
        '  <Applications>\n'
        '    <Application Id="Minecraft" Executable="GameLaunchHelper.exe" EntryPoint="Windows.FullTrustApplication" />\n'
        '  </Applications>\n'
        '</Package>\n'
    )

    def test_empreinte_de_l_editeur_microsoft(self):
        editeur = "CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US"
        self.assertEqual(gl.package_family_hash(editeur), "8wekyb3d8bbwe")

    def test_minecraft_launcher(self):
        self.make_file("XboxGames", "Minecraft Launcher", "Content", "appxmanifest.xml", text=self.MANIFEST)
        self.make_dir("XboxGames", "GameSave")
        jeux = gl.find_xbox_games([self.base])
        self.assertEqual(len(jeux), 1)
        self.assertEqual(jeux[0]["name"], "Minecraft Launcher")
        self.assertEqual(
            jeux[0]["path"], "shell:AppsFolder\\Microsoft.4297127D64EC6_8wekyb3d8bbwe!Minecraft"
        )

    def test_aucun_dossier_xbox(self):
        self.assertEqual(gl.find_xbox_games([self.base]), [])


class AmazonTests(TempFolderCase):
    def test_jeu_installe(self):
        dossier = self.make_dir("Amazon", "Jeu")
        db = self.base / "GameInstallInfo.sqlite"
        connexion = sqlite3.connect(db)
        connexion.execute("CREATE TABLE DbSet (Id TEXT, ProductTitle TEXT, InstallDirectory TEXT, Installed INTEGER)")
        connexion.execute("INSERT INTO DbSet VALUES ('amzn1.abc', 'Super Jeu', ?, 1)", (str(dossier),))
        connexion.execute("INSERT INTO DbSet VALUES ('amzn1.def', 'Desinstalle', ?, 0)", (str(dossier),))
        connexion.commit()
        connexion.close()
        jeux = gl.find_amazon_games(db)
        self.assertEqual(jeux, [gl.make_game("Super Jeu", "amazon-games://play/amzn1.abc", "Amazon Games")])

    def test_base_absente_ou_illisible(self):
        self.assertEqual(gl.find_amazon_games(self.base / "rien.sqlite"), [])
        faux = self.make_file("faux.sqlite", text="ce n'est pas une base")
        self.assertEqual(gl.find_amazon_games(faux), [])


class FindAllTests(unittest.TestCase):
    def test_un_detecteur_qui_plante_n_empeche_pas_les_autres(self):
        def bon():
            return [gl.make_game("B jeu", "x", "S1"), gl.make_game("a jeu", "y", "S1")]

        def mauvais():
            raise RuntimeError("boum")

        jeux, erreurs = gl.find_all_games([("Bon", bon), ("Mauvais", mauvais)])
        self.assertEqual([j["name"] for j in jeux], ["a jeu", "B jeu"])
        self.assertEqual(len(erreurs), 1)
        self.assertIn("Mauvais", erreurs[0])

    def test_chaque_launcher_apparait_meme_vide_ou_en_panne(self):
        def bon():
            return [gl.make_game("Jeu", "x", "S1")]

        def vide():
            return []

        def mauvais():
            raise RuntimeError("boum")

        sections = gl.find_games_by_launcher([("Bon", bon), ("Vide", vide), ("Mauvais", mauvais)])
        self.assertEqual([s[0] for s in sections], ["Bon", "Vide", "Mauvais"])
        self.assertEqual(len(sections[0][1]), 1)
        self.assertEqual(sections[1], ("Vide", [], None))
        self.assertEqual(sections[2], ("Mauvais", [], "boum"))

    def test_adresses_autorisees(self):
        prefixes = gl.ALLOWED_URI_PREFIXES
        for adresse in (
            "steam://rungameid/1",
            "com.epicgames.launcher://apps/a%3Ab%3Ac?action=launch",
            "uplay://launch/5266/0",
            "battlenet://WTCG",
            "amazon-games://play/x",
            "shell:AppsFolder\\Microsoft.X_8wekyb3d8bbwe!App",
        ):
            self.assertTrue(adresse.lower().startswith(prefixes), adresse)
        for adresse in ("http://x", "ms-msdt://id", "file://C:/x.exe", "shell:startup"):
            self.assertFalse(adresse.lower().startswith(prefixes), adresse)


if __name__ == "__main__":
    unittest.main()
