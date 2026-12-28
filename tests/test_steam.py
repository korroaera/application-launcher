"""Tests de la detection Steam (v0.3). Aucun vrai dossier Steam n'est necessaire."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import steam_library  # noqa: E402


def manifest(appid, name, flags="4"):
    """Contenu d'un appmanifest, avec un identifiant de compte factice (qui ne doit jamais ressortir)."""
    return (
        '"AppState"\n{\n'
        f'\t"appid"\t\t"{appid}"\n'
        f'\t"name"\t\t"{name}"\n'
        f'\t"StateFlags"\t\t"{flags}"\n'
        '\t"LastOwner"\t\t"76561100000000000"\n'
        '\t"InstalledDepots"\n\t{\n\t\t"1"\n\t\t{\n\t\t\t"size"\t\t"10"\n\t\t}\n\t}\n'
        '}\n'
    )


class ParseVdfTests(unittest.TestCase):
    def test_imbrication_et_antislash(self):
        texte = '"a"\n{\n\t"path"\t\t"G:\\\\SteamLibrary"\n\t"sub"\n\t{\n\t\t"k"\t"v"\n\t}\n}\n'
        data = steam_library.parse_vdf(texte)
        self.assertEqual(data["a"]["path"], "G:\\SteamLibrary")
        self.assertEqual(data["a"]["sub"], {"k": "v"})

    def test_texte_vide_ou_abime(self):
        self.assertEqual(steam_library.parse_vdf(""), {})
        steam_library.parse_vdf('"a" { "b" ')  # ne doit pas planter
        steam_library.parse_vdf("} } }")


class FindGamesTests(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        base = Path(self._folder.name)
        self.steam = base / "Steam"
        self.second = base / "Jeux Steam"
        for library in (self.steam, self.second):
            (library / "steamapps").mkdir(parents=True)

    def write_libraries(self):
        second = str(self.second).replace("\\", "\\\\")
        main = str(self.steam).replace("\\", "\\\\")
        texte = (
            '"libraryfolders"\n{\n'
            f'\t"0"\n\t{{\n\t\t"path"\t\t"{main}"\n\t}}\n'
            f'\t"1"\n\t{{\n\t\t"path"\t\t"{second}"\n\t}}\n'
            '}\n'
        )
        (self.steam / "steamapps" / "libraryfolders.vdf").write_text(texte, encoding="utf-8")

    def write_game(self, library, appid, name, flags="4"):
        fichier = library / "steamapps" / f"appmanifest_{appid}.acf"
        fichier.write_text(manifest(appid, name, flags), encoding="utf-8")

    def test_trouve_les_jeux_des_deux_bibliotheques_tries_par_nom(self):
        self.write_libraries()
        self.write_game(self.steam, "10", "Zelda Like")
        self.write_game(self.second, "20", "apex test")
        self.write_game(self.second, "30", "Valheim")
        jeux = steam_library.find_games(self.steam)
        self.assertEqual([j["name"] for j in jeux], ["apex test", "Valheim", "Zelda Like"])
        self.assertEqual(jeux[1]["path"], "steam://rungameid/30")

    def test_ignore_non_installes_et_outils(self):
        self.write_libraries()
        self.write_game(self.steam, "10", "Vrai Jeu")
        self.write_game(self.steam, "11", "Jeu en telechargement", flags="1026")
        self.write_game(self.steam, "228980", "Steamworks Common Redistributables")
        self.write_game(self.steam, "12", "Proton 9.0")
        jeux = steam_library.find_games(self.steam)
        self.assertEqual([j["name"] for j in jeux], ["Vrai Jeu"])

    def test_aucune_donnee_de_compte_dans_le_resultat(self):
        self.write_libraries()
        self.write_game(self.steam, "10", "Vrai Jeu")
        jeu = steam_library.find_games(self.steam)[0]
        self.assertEqual(sorted(jeu), ["appid", "name", "path"])
        self.assertNotIn("7656110", repr(jeu))

    def test_bibliotheque_en_double_ou_absente(self):
        self.write_libraries()
        self.write_game(self.steam, "10", "Vrai Jeu")
        dossiers = steam_library.library_folders(self.steam)
        self.assertEqual(len(dossiers), 2)

    def test_sans_libraryfolders_on_lit_quand_meme_le_dossier_principal(self):
        self.write_game(self.steam, "10", "Vrai Jeu")
        jeux = steam_library.find_games(self.steam)
        self.assertEqual([j["name"] for j in jeux], ["Vrai Jeu"])

    def test_manifeste_abime_ignore(self):
        self.write_libraries()
        (self.steam / "steamapps" / "appmanifest_99.acf").write_text("n'importe quoi {{{", encoding="utf-8")
        self.write_game(self.steam, "10", "Vrai Jeu")
        self.assertEqual(len(steam_library.find_games(self.steam)), 1)


if __name__ == "__main__":
    unittest.main()
