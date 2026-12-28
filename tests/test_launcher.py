"""Tests de l'Application Launcher (v0.4).

Lancer depuis la racine du projet : python -m unittest discover -s tests -v
Aucun test n'ecrit dans le vrai fichier de sauvegarde de l'utilisateur,
et aucun test ne lance un vrai jeu.
"""

import json
import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import game_launchers  # noqa: E402
import launcher  # noqa: E402

STEAM_GAME = game_launchers.make_game("Valheim", "steam://rungameid/892970", "Steam")
OTHER_GAME = game_launchers.make_game("Apex", "steam://rungameid/1172470", "Steam")
RIOT_CLIENT = r"C:\Riot Games\Riot Client\RiotClientServices.exe"
VALORANT = game_launchers.make_game(
    "VALORANT", RIOT_CLIENT, "Riot Games", "--launch-product=valorant --launch-patchline=live"
)
LEAGUE = game_launchers.make_game(
    "League of Legends", RIOT_CLIENT, "Riot Games", "--launch-product=league_of_legends --launch-patchline=live"
)


class DisplayNameTests(unittest.TestCase):
    def test_nom_sans_extension(self):
        chemin = r"C:\Jeux\Valheim\valheim.exe"
        self.assertEqual(launcher.display_name(chemin), "valheim")

    def test_nom_avec_espaces(self):
        chemin = r"C:\Apps\Mon Appli.lnk"
        self.assertEqual(launcher.display_name(chemin), "Mon Appli")


class LaunchTests(unittest.TestCase):
    def test_fichier_introuvable(self):
        with self.assertRaises(FileNotFoundError):
            launcher.launch(r"C:\ce\fichier\nexiste\pas.exe")

    def test_lance_un_script_inoffensif(self):
        """Lance un .bat temporaire qui ecrit un fichier, puis verifie qu'il a tourne."""
        with tempfile.TemporaryDirectory() as folder:
            marker = Path(folder) / "marqueur.txt"
            script = Path(folder) / "test launch.bat"
            contenu = f'@echo off\r\necho ok> "{marker}"\r\n'
            script.write_text(contenu, encoding="ascii")
            launcher.launch(script)
            for _ in range(50):  # attend jusqu'a 5 secondes
                if marker.exists():
                    break
                time.sleep(0.1)
            self.assertTrue(marker.exists(), "Le script n'a pas ete execute")

    def test_lancement_avec_arguments(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "client.exe"
            exe.write_bytes(b"")
            with mock.patch("launcher.os.startfile") as startfile:
                launcher.launch(str(exe), "--launch-product=valorant")
            startfile.assert_called_once_with(
                str(exe), arguments="--launch-product=valorant", cwd=str(exe.parent)
            )

    def test_jeu_steam_lance_la_bonne_adresse(self):
        with mock.patch("launcher.os.startfile") as startfile:
            launcher.launch(STEAM_GAME["path"])
        startfile.assert_called_once_with("steam://rungameid/892970")

    def test_toutes_les_adresses_des_launchers_sont_lancables(self):
        adresses = (
            "com.epicgames.launcher://apps/fn%3Aabc%3AFortnite?action=launch&silent=true",
            "uplay://launch/5266/0",
            "battlenet://WTCG",
            "amazon-games://play/amzn1.abc",
            "shell:AppsFolder\\Microsoft.4297127D64EC6_8wekyb3d8bbwe!Minecraft",
        )
        for adresse in adresses:
            with mock.patch("launcher.os.startfile") as startfile:
                launcher.launch(adresse)
                startfile.assert_called_once_with(adresse)

    def test_adresse_non_autorisee_refusee(self):
        with mock.patch("launcher.os.startfile") as startfile:
            for adresse in ("ms-msdt://id/x", "http://exemple.com", "file://C:/x.exe", "shell:startup"):
                with self.assertRaises(PermissionError):
                    launcher.launch(adresse)
        startfile.assert_not_called()


class StorageTests(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.data_file = Path(self._folder.name) / "sous dossier" / "data.json"

    def test_fichier_absent_donne_liste_vide(self):
        self.assertEqual(launcher.load_entries(self.data_file), [])

    def test_sauvegarde_puis_lecture(self):
        entries = [{"name": "Valheim", "path": r"C:\Jeux\valheim.exe"}, {"name": "Éé", "path": r"C:\x y\z.lnk"}]
        launcher.save_entries(entries, self.data_file)
        self.assertEqual(launcher.load_entries(self.data_file), entries)

    def test_arguments_et_source_sont_conserves(self):
        entries = [{"name": "VALORANT", "path": RIOT_CLIENT, "args": "--x", "source": "Riot Games"}]
        launcher.save_entries(entries, self.data_file)
        self.assertEqual(launcher.load_entries(self.data_file), entries)

    def test_anciennes_sauvegardes_sans_arguments_restent_lisibles(self):
        self.data_file.parent.mkdir(parents=True)
        ancien = {"version": 1, "entries": [{"name": "Valheim", "path": "steam://rungameid/892970"}]}
        self.data_file.write_text(json.dumps(ancien), encoding="utf-8")
        self.assertEqual(launcher.load_entries(self.data_file), ancien["entries"])

    def test_pas_de_fichier_temporaire_laisse(self):
        launcher.save_entries([], self.data_file)
        noms = sorted(p.name for p in self.data_file.parent.iterdir())
        self.assertEqual(noms, ["data.json"])

    def test_fichier_abime_est_mis_de_cote(self):
        self.data_file.parent.mkdir(parents=True)
        self.data_file.write_text("{ ceci n'est pas du json", encoding="utf-8")
        self.assertEqual(launcher.load_entries(self.data_file), [])
        self.assertFalse(self.data_file.exists())
        self.assertTrue(self.data_file.with_name("data.json.bak").exists())

    def test_entrees_invalides_ignorees(self):
        self.data_file.parent.mkdir(parents=True)
        contenu = {"entries": [{"name": "ok", "path": "C:\\a.exe"}, {"name": 3}, "texte", {"path": "x"}]}
        self.data_file.write_text(json.dumps(contenu), encoding="utf-8")
        self.assertEqual(launcher.load_entries(self.data_file), [{"name": "ok", "path": "C:\\a.exe"}])


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.data_file = Path(self._folder.name) / "data.json"
        self.fake_app = Path(self._folder.name) / "Mon Jeu.exe"
        self.fake_app.write_bytes(b"")
        self.root = tk.Tk()
        self.root.withdraw()  # aucune fenetre visible pendant le test
        self.addCleanup(self.root.destroy)

    def make_app(self):
        return launcher.LauncherApp(self.root, data_file=self.data_file)

    def test_la_fenetre_se_cree(self):
        app = self.make_app()
        self.assertEqual(app.entries, [])
        self.assertIn(launcher.__version__, self.root.title())

    def test_ajout_sauvegarde_et_survit_a_la_fermeture(self):
        app = self.make_app()
        self.assertTrue(app.add_path(str(self.fake_app)))
        app.root.update_idletasks()
        second = launcher.LauncherApp(tk.Toplevel(self.root), data_file=self.data_file)
        self.assertEqual([e["name"] for e in second.entries], ["Mon Jeu"])
        self.assertEqual(len(second.tree.get_children()), 1)

    def test_pas_de_doublon(self):
        app = self.make_app()
        self.assertTrue(app.add_path(str(self.fake_app)))
        self.assertFalse(app.add_path(str(self.fake_app).upper()))
        self.assertEqual(len(app.entries), 1)

    def test_suppression_sauvegardee_sans_effacer_le_fichier(self):
        app = self.make_app()
        app.add_path(str(self.fake_app))
        app.tree.selection_set("0")
        app.remove_selected()
        self.assertEqual(app.entries, [])
        self.assertEqual(launcher.load_entries(self.data_file), [])
        self.assertTrue(self.fake_app.exists(), "Le fichier de l'appli ne doit jamais etre supprime")

    def test_suppression_sans_selection(self):
        app = self.make_app()
        app.add_path(str(self.fake_app))
        app.tree.selection_set(())
        app.remove_selected()
        self.assertEqual(len(app.entries), 1)

    def test_suppression_du_milieu_garde_les_bonnes_lignes(self):
        autres = []
        for nom in ("A", "B", "C"):
            fichier = Path(self._folder.name) / f"{nom}.exe"
            fichier.write_bytes(b"")
            autres.append(fichier)
        app = self.make_app()
        for fichier in autres:
            app.add_path(str(fichier))
        app.tree.selection_set("1")
        app.remove_selected()
        self.assertEqual([e["name"] for e in app.entries], ["A", "C"])

    def test_appli_introuvable_est_signalee(self):
        launcher.save_entries([{"name": "Fantome", "path": r"C:\nexiste\pas.exe"}], self.data_file)
        app = self.make_app()
        self.assertEqual(app.tree.item("0", "values")[3], "Introuvable")

    def test_jeu_steam_n_est_pas_signale_introuvable(self):
        app = self.make_app()
        app.add_games([STEAM_GAME])
        self.assertEqual(app.tree.item("0", "values")[3], "")

    def test_colonne_source(self):
        launcher.save_entries(
            [
                {"name": "Ancien Steam", "path": "steam://rungameid/1"},
                {"name": "Manuel", "path": str(self.fake_app)},
                {"name": "Riot", "path": RIOT_CLIENT, "args": "--x", "source": "Riot Games"},
            ],
            self.data_file,
        )
        app = self.make_app()
        sources = [app.tree.item(str(i), "values")[1] for i in range(3)]
        self.assertEqual(sources, ["Steam", "", "Riot Games"])

    def test_ajout_de_jeux_sauvegarde_et_sans_doublon(self):
        app = self.make_app()
        self.assertEqual(app.add_games([STEAM_GAME, OTHER_GAME]), 2)
        self.assertEqual(app.add_games([STEAM_GAME]), 0)
        sauvegarde = launcher.load_entries(self.data_file)
        self.assertEqual([e["name"] for e in sauvegarde], ["Valheim", "Apex"])
        self.assertEqual(sauvegarde[0]["path"], "steam://rungameid/892970")
        self.assertEqual(sauvegarde[0]["source"], "Steam")

    def test_deux_jeux_meme_programme_arguments_differents(self):
        app = self.make_app()
        self.assertEqual(app.add_games([VALORANT, LEAGUE]), 2)
        self.assertEqual(app.add_games([VALORANT]), 0)
        sauvegarde = launcher.load_entries(self.data_file)
        self.assertEqual([e["args"] for e in sauvegarde], [VALORANT["args"], LEAGUE["args"]])

    def test_lancer_un_jeu_steam_depuis_la_liste(self):
        app = self.make_app()
        app.add_games([STEAM_GAME])
        app.tree.selection_set("0")
        with mock.patch("launcher.os.startfile") as startfile:
            app.launch_selected()
        startfile.assert_called_once_with("steam://rungameid/892970")

    def test_lancer_un_jeu_avec_arguments_depuis_la_liste(self):
        client = Path(self._folder.name) / "RiotClientServices.exe"
        client.write_bytes(b"")
        jeu = game_launchers.make_game("VALORANT", str(client), "Riot Games", "--launch-product=valorant")
        app = self.make_app()
        app.add_games([jeu])
        app.tree.selection_set("0")
        with mock.patch("launcher.os.startfile") as startfile:
            app.launch_selected()
        startfile.assert_called_once_with(
            str(client), arguments="--launch-product=valorant", cwd=str(client.parent)
        )

    def test_detection_affiche_chaque_launcher_meme_vide(self):
        app = self.make_app()
        sections = [("Steam", [STEAM_GAME], None), ("Epic Games", [], None), ("GOG", [], "panne")]
        with mock.patch("launcher.game_launchers.find_games_by_launcher", return_value=sections):
            with mock.patch("launcher.GamePickerDialog") as dialogue:
                app.detect_games()
        dialogue.assert_called_once()
        self.assertEqual(dialogue.call_args.kwargs["sections"], sections)
        self.assertEqual(app.entries, [])


class GamePickerTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.resultat = None

    def make_dialog(self, existing=()):
        def on_confirm(jeux):
            self.resultat = jeux

        return launcher.GamePickerDialog(
            self.root, "Test", [STEAM_GAME, OTHER_GAME], set(existing), on_confirm
        )

    def test_tout_est_coche_par_defaut(self):
        dialogue = self.make_dialog()
        self.assertEqual(dialogue.selected_games(), [STEAM_GAME, OTHER_GAME])

    def test_decocher_un_jeu(self):
        dialogue = self.make_dialog()
        dialogue.toggle("0")
        self.assertEqual(dialogue.selected_games(), [OTHER_GAME])
        dialogue.toggle("0")
        self.assertEqual(dialogue.selected_games(), [STEAM_GAME, OTHER_GAME])

    def test_jeu_deja_dans_la_liste_n_est_pas_selectionnable(self):
        dialogue = self.make_dialog(existing={launcher.entry_key(STEAM_GAME)})
        self.assertEqual(dialogue.selected_games(), [OTHER_GAME])
        dialogue.toggle("0")
        dialogue.set_all(True)
        self.assertEqual(dialogue.selected_games(), [OTHER_GAME])

    def test_tout_decocher_puis_confirmer_n_ajoute_rien(self):
        dialogue = self.make_dialog()
        dialogue.set_all(False)
        dialogue.confirm()
        self.assertEqual(self.resultat, [])

    def test_confirmer_renvoie_la_selection(self):
        dialogue = self.make_dialog()
        dialogue.toggle("1")
        dialogue.confirm()
        self.assertEqual(self.resultat, [STEAM_GAME])

    def make_sections_dialog(self):
        sections = [
            ("Steam", [STEAM_GAME], None),
            ("Epic Games", [], None),
            ("GOG", [], "panne"),
            ("Xbox", [OTHER_GAME], None),
        ]
        return launcher.GamePickerDialog(
            self.root, "Test", [], set(), lambda jeux: None, sections=sections
        )

    def test_sections_affichent_les_launchers_vides(self):
        dialogue = self.make_sections_dialog()
        noms = [dialogue.tree.set(iid, "name") for iid in dialogue.tree.get_children()]
        for label in ("Steam", "Epic Games", "GOG", "Xbox"):
            self.assertIn(label, noms)
        self.assertEqual(noms.count("Aucun jeu dans ce launcher"), 1)
        self.assertIn("Launcher illisible : panne", noms)

    def test_sections_les_titres_ne_sont_pas_cochables(self):
        dialogue = self.make_sections_dialog()
        dialogue.toggle("h0")
        dialogue.toggle("e1")
        dialogue.toggle("e2")
        self.assertEqual(dialogue.selected_games(), [STEAM_GAME, OTHER_GAME])
        dialogue.set_all(False)
        self.assertEqual(dialogue.selected_games(), [])


if __name__ == "__main__":
    unittest.main()
