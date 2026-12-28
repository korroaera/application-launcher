"""Tests de l'Application Launcher (v0.1). Lancer avec : python -m unittest -v"""

import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path

import launcher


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


class InterfaceTests(unittest.TestCase):
    def test_la_fenetre_se_cree(self):
        root = tk.Tk()
        root.withdraw()  # aucune fenetre visible pendant le test
        try:
            app = launcher.LauncherApp(root)
            self.assertEqual(app.entries, [])
            self.assertIn(launcher.__version__, root.title())
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
