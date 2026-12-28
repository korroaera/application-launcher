"""Application Launcher - lance n'importe quelle appli ou jeu depuis une seule fenetre.

Version 0.1 : liste en memoire, bouton Ajouter, bouton Lancer.
(La sauvegarde de la liste arrive en v0.2.)
"""

import os
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

__version__ = "0.1"
APP_TITLE = f"Application Launcher v{__version__}"

FILETYPES = [
    ("Applications et raccourcis", "*.exe *.lnk *.bat *.cmd *.url"),
    ("Tous les fichiers", "*.*"),
]


def display_name(path):
    """Nom affiche dans la liste : le nom du fichier sans l'extension."""
    return Path(path).stem


def launch(path):
    """Lance une appli ou un jeu a partir de son chemin.

    Le dossier de travail est celui du programme, car beaucoup de jeux
    en ont besoin pour trouver leurs fichiers.
    Leve FileNotFoundError si le fichier n'existe pas.
    """
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"Fichier introuvable : {target}")
    os.startfile(str(target), cwd=str(target.parent))


class LauncherApp:
    def __init__(self, root):
        self.root = root
        self.entries = []  # liste de dictionnaires {"name": ..., "path": ...}
        root.title(APP_TITLE)
        root.geometry("640x420")
        root.minsize(480, 300)
        self._build_ui()

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")
        add_button = ttk.Button(top, text="Ajouter", command=self.add_entry)
        add_button.pack(side="left")
        launch_button = ttk.Button(top, text="Lancer", command=self.launch_selected)
        launch_button.pack(side="left", padx=(8, 0))

        middle = ttk.Frame(self.root, padding=(10, 0))
        middle.pack(fill="both", expand=True)
        columns = ("name", "path")
        self.tree = ttk.Treeview(middle, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("name", text="Nom")
        self.tree.heading("path", text="Chemin")
        self.tree.column("name", width=180, anchor="w")
        self.tree.column("path", width=420, anchor="w")
        scroll = ttk.Scrollbar(middle, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda _event: self.launch_selected())
        self.tree.bind("<Return>", lambda _event: self.launch_selected())

        self.status = tk.StringVar(value="Ajoute une appli ou un jeu pour commencer.")
        ttk.Label(self.root, textvariable=self.status, padding=10).pack(fill="x")

    def add_entry(self):
        path = filedialog.askopenfilename(title="Choisis une appli ou un jeu", filetypes=FILETYPES)
        if not path:
            return
        path = os.path.normpath(path)
        if any(entry["path"].lower() == path.lower() for entry in self.entries):
            self.status.set("Cette appli est deja dans la liste.")
            return
        entry = {"name": display_name(path), "path": path}
        self.entries.append(entry)
        self.tree.insert("", "end", values=(entry["name"], entry["path"]))
        self.status.set(f"Ajoute : {entry['name']}")

    def launch_selected(self):
        selection = self.tree.selection()
        if not selection:
            self.status.set("Selectionne d'abord une appli dans la liste.")
            return
        name, path = self.tree.item(selection[0], "values")
        try:
            launch(path)
        except OSError as error:  # FileNotFoundError est une OSError
            messagebox.showerror("Impossible de lancer", f"{name}\n\n{error}")
            self.status.set(f"Echec : {name}")
            return
        self.status.set(f"Lance : {name}")


def main():
    root = tk.Tk()
    LauncherApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
