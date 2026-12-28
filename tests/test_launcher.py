"""Tests de l'Application Launcher (v0.3).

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

import launcher  # noqa: E402

STEAM_GAME = {"name": "Valheim", "appid": "892970", "path": "steam://rungameid/892970"}
OTHER_GAME = {"name": "Apex", "appid": "1172470", "path": "steam://rungameid/1172470"}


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

    def test_jeu_steam_lance_la_bonne_adresse(self):
        with mock.patch("launcher.os.startfile") as startfile:
            launcher.launch(STEAM_GAME["path"])
        startfile.assert_called_once_with("steam://rungameid/892970")

    def test_adresse_non_autorisee_refusee(self):
        with mock.patch("launcher.os.startfile") as startfile:
            for adresse in ("ms-msdt://id/x", "http://exemple.com", "file://C:/x.exe"):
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
        self.assertEqual(app.tree.item("0", "values")[2], "Introuvable")

    def test_jeu_steam_n_est_pas_signale_introuvable(self):
        app = self.make_app()
        app.add_games([STEAM_GAME])
        self.assertEqual(app.tree.item("0", "values")[2], "")

    def test_ajout_de_jeux_steam_sauvegarde_et_sans_doublon(self):
        app = self.make_app()
        self.assertEqual(app.add_games([STEAM_GAME, OTHER_GAME]), 2)
        self.assertEqual(app.add_games([STEAM_GAME]), 0)
        sauvegarde = launcher.load_entries(self.data_file)
        self.assertEqual([e["name"] for e in sauvegarde], ["Valheim", "Apex"])
        self.assertEqual(sauvegarde[0]["path"], "steam://rungameid/892970")

    def test_lancer_un_jeu_steam_depuis_la_liste(self):
        app = self.make_app()
        app.add_games([STEAM_GAME])
        app.tree.selection_set("0")
        with mock.patch("launcher.os.startfile") as startfile:
            app.launch_selected()
        startfile.assert_called_once_with("steam://rungameid/892970")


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
        dialogue = self.make_dialog(existing={STEAM_GAME["path"].lower()})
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


if __name__ == "__main__":
    unittest.main()
