"""Tests du bouton Nouveautes et de la fenetre de choix (v0.5).

Aucun vrai scan, aucune vraie liste : tout est simule dans des dossiers temporaires.
"""

import os
import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import app_scanner as scan  # noqa: E402
import launcher  # noqa: E402


def candidat(nom, chemin, categorie=scan.CATEGORY_GAME, source="Menu Demarrer"):
    return scan.make_candidate(nom, chemin, source, categorie, f"id:{chemin.lower()}")


class NewsTests(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        self.data_file = Path(self._folder.name) / "data.json"
        self.state_file = Path(self._folder.name) / "scan_state.json"
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def make_app(self, **options):
        return launcher.LauncherApp(self.root, data_file=self.data_file, **options)

    def texte_bouton(self, app):
        return app.news_button.cget("text")

    def test_pas_de_scan_par_defaut(self):
        app = self.make_app()
        self.assertIsNone(app._scan_thread)
        self.assertEqual(self.texte_bouton(app), "Nouveautes")

    def test_scan_en_arriere_plan_met_a_jour_le_bouton(self):
        app = self.make_app(auto_scan=True, scanner=lambda: [candidat("Jeu", r"C:\Jeux\jeu.exe")])
        fin = time.time() + 5
        while time.time() < fin and not self.texte_bouton(app).startswith("Nouveautes ("):
            self.root.update()
            time.sleep(0.05)
        self.assertEqual(self.texte_bouton(app), "Nouveautes (1)")

    def test_un_scan_qui_plante_ne_gene_pas(self):
        def scanner():
            raise RuntimeError("boum")

        app = self.make_app()
        app._scan_worker(scanner)
        self.assertTrue(app._scan_done)
        self.assertEqual(app._scan_result, [])
        app.on_scan_done(app._scan_result)
        self.assertEqual(self.texte_bouton(app), "Nouveautes (0)")

    def test_les_outils_ne_comptent_pas(self):
        app = self.make_app()
        app.on_scan_done(
            [candidat("Jeu", r"C:\a.exe"), candidat("Setup", r"C:\b.exe", scan.CATEGORY_OTHER)]
        )
        self.assertEqual(self.texte_bouton(app), "Nouveautes (1)")

    def test_ce_qui_est_deja_dans_la_liste_n_est_pas_propose(self):
        fichier = Path(self._folder.name) / "Mon Jeu.exe"
        fichier.write_bytes(b"")
        app = self.make_app()
        app.add_path(str(fichier))
        app.on_scan_done([candidat("Mon Jeu", os.path.normpath(str(fichier)))])
        self.assertEqual(app.scan_visible, [])
        self.assertEqual(self.texte_bouton(app), "Nouveautes (0)")

    def test_la_fenetre_est_rangee_par_categorie(self):
        app = self.make_app()
        app.on_scan_done(
            [
                candidat("Jeu", r"C:\a.exe"),
                candidat("Appli", r"C:\b.exe", scan.CATEGORY_APP),
                candidat("Setup", r"C:\c.exe", scan.CATEGORY_OTHER),
            ]
        )
        with mock.patch("launcher.GamePickerDialog") as dialogue:
            app.show_news()
        dialogue.assert_called_once()
        options = dialogue.call_args.kwargs
        self.assertEqual([s[0] for s in options["sections"]], list(scan.CATEGORIES))
        self.assertEqual(options["on_ignore"], app.ignore_scanned)
        self.assertEqual(dialogue.call_args.args[4], app.add_scanned)

    def test_ouvrir_la_fenetre_marque_les_nouveautes_comme_vues(self):
        app = self.make_app()
        app.on_scan_done([candidat("Jeu", r"C:\a.exe")])
        with mock.patch("launcher.GamePickerDialog"):
            app.show_news()
        self.assertEqual(self.texte_bouton(app), "Nouveautes (0)")
        self.assertEqual(len(scan.load_state(self.state_file)["seen"]), 1)
        # la prochaine fois, l'element est encore propose, mais plus compte ni coche d'avance
        self.assertEqual(len(app.scan_visible), 1)
        self.assertFalse(app.scan_visible[0]["new"])

    def test_rien_de_nouveau_affiche_un_message(self):
        app = self.make_app()
        app.on_scan_done([])
        with mock.patch("launcher.messagebox.showinfo") as info:
            with mock.patch("launcher.GamePickerDialog") as dialogue:
                app.show_news()
        info.assert_called_once()
        dialogue.assert_not_called()

    def test_pendant_la_recherche_le_bouton_patiente(self):
        app = self.make_app()
        app._scan_thread = object()  # un scan est en cours
        with mock.patch("launcher.GamePickerDialog") as dialogue:
            app.show_news()
        dialogue.assert_not_called()
        self.assertIn("Recherche en cours", app.status.get())

    def test_ajouter_depuis_les_nouveautes(self):
        app = self.make_app()
        elem = candidat("Jeu", r"C:\Jeux\jeu.exe", source="Dossier de jeux")
        app.on_scan_done([elem])
        self.assertEqual(app.add_scanned(app.scan_visible), 1)
        self.assertEqual(app.entries, [{"name": "Jeu", "path": r"C:\Jeux\jeu.exe", "source": "Dossier de jeux"}])
        self.assertEqual(app.scan_visible, [])
        self.assertEqual(self.texte_bouton(app), "Nouveautes (0)")

    def test_ignorer_est_definitif(self):
        app = self.make_app()
        elem = candidat("Jeu", r"C:\Jeux\jeu.exe")
        app.on_scan_done([elem])
        app.ignore_scanned(app.scan_visible)
        self.assertEqual(app.scan_visible, [])
        self.assertEqual(app.entries, [])
        # meme apres un redemarrage de l'appli
        autre = launcher.LauncherApp(tk.Toplevel(self.root), data_file=self.data_file)
        autre.on_scan_done([elem])
        self.assertEqual(autre.scan_visible, [])


class NewsDialogTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.confirme = None
        self.ignore = None

    def make_dialog(self):
        jeu = dict(candidat("Jeu", r"C:\a.exe"), new=True, preselect=True)
        appli = dict(candidat("Appli", r"C:\b.exe", scan.CATEGORY_APP), new=True, preselect=False)
        vu = dict(candidat("Vu", r"C:\c.exe"), new=False, preselect=False)
        sections = [(scan.CATEGORY_GAME, [jeu, vu], None), (scan.CATEGORY_APP, [appli], None), ("Vide", [], None)]
        self.elements = (jeu, appli, vu)
        return launcher.GamePickerDialog(
            self.root,
            "Test",
            [],
            set(),
            lambda choisis: setattr(self, "confirme", choisis),
            sections=sections,
            empty_text="Rien dans cette categorie",
            on_ignore=lambda choisis: setattr(self, "ignore", choisis),
        )

    def test_seuls_les_jeux_nouveaux_sont_coches_d_avance(self):
        dialogue = self.make_dialog()
        jeu, appli, vu = self.elements
        self.assertEqual(dialogue.selected_games(), [jeu])

    def test_note_nouveau_et_texte_des_sections_vides(self):
        dialogue = self.make_dialog()
        notes = [dialogue.tree.set(iid, "note") for iid in dialogue.tree.get_children()]
        noms = [dialogue.tree.set(iid, "name") for iid in dialogue.tree.get_children()]
        self.assertEqual(notes.count("Nouveau"), 2)
        self.assertIn("Rien dans cette categorie", noms)

    def test_cocher_une_appli_puis_ajouter(self):
        dialogue = self.make_dialog()
        dialogue.toggle("2")  # Appli (le 3e element, apres Jeu et Vu)
        dialogue.confirm()
        self.assertEqual([c["name"] for c in self.confirme], ["Jeu", "Appli"])
        self.assertIsNone(self.ignore)

    def test_ignorer_la_selection(self):
        dialogue = self.make_dialog()
        dialogue.ignore()
        self.assertEqual([c["name"] for c in self.ignore], ["Jeu"])
        self.assertIsNone(self.confirme)


if __name__ == "__main__":
    unittest.main()
