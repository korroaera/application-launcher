"""Detection des jeux Steam installes (lecture seule des fichiers locaux).

On lit la liste des bibliotheques (libraryfolders.vdf) et les fichiers appmanifest
de chaque jeu. Aucun compte, mot de passe ou identifiant n'est lu ni garde :
on ne retient que le numero du jeu (appid) et son nom.
"""

import os
import re
from pathlib import Path

TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])')
INSTALLED_FLAG = 4  # bit "completement installe" dans StateFlags
SKIPPED_APPIDS = {"228980"}  # Steamworks Common Redistributables
SKIPPED_WORDS = ("redistributable", "steamworks common", "proton", "steam linux runtime")
URI_PREFIX = "steam://rungameid/"


def parse_vdf(text):
    """Lit le format texte de Valve (VDF / ACF) et renvoie des dictionnaires imbriques."""
    root = {}
    stack = [root]
    key = None
    for match in TOKEN.finditer(text):
        word, brace = match.groups()
        if brace == "{":
            child = {}
            stack[-1][key] = child
            stack.append(child)
            key = None
        elif brace == "}":
            if len(stack) > 1:
                stack.pop()
            key = None
        else:
            word = re.sub(r"\\(.)", r"\1", word)
            if key is None:
                key = word
            else:
                stack[-1][key] = word
                key = None
    return root


def find_steam_path():
    """Trouve le dossier d'installation de Steam, ou None."""
    candidates = []
    try:
        import winreg
        places = (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
        )
        for hive, subkey, value in places:
            try:
                with winreg.OpenKey(hive, subkey) as key:
                    candidates.append(winreg.QueryValueEx(key, value)[0])
            except OSError:
                pass
    except ImportError:
        pass
    candidates.append(r"C:\Program Files (x86)\Steam")
    for candidate in candidates:
        path = Path(candidate)
        if (path / "steamapps").is_dir():
            return path
    return None


def library_folders(steam_path):
    """Liste les bibliotheques de jeux (Steam peut en avoir sur plusieurs disques)."""
    steam_path = Path(steam_path)
    folders = [steam_path]
    vdf = steam_path / "steamapps" / "libraryfolders.vdf"
    try:
        data = parse_vdf(vdf.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        data = {}
    section = data.get("libraryfolders")
    if isinstance(section, dict):
        for entry in section.values():
            if isinstance(entry, dict) and isinstance(entry.get("path"), str):
                folders.append(Path(entry["path"]))
    unique = []
    seen = set()
    for folder in folders:
        key = os.path.normcase(os.path.normpath(str(folder)))
        if key not in seen and (folder / "steamapps").is_dir():
            seen.add(key)
            unique.append(folder)
    return unique


def read_game(manifest):
    """Lit un appmanifest. Renvoie {"name", "appid", "path"} ou None si ce n'est pas un jeu installe."""
    try:
        data = parse_vdf(Path(manifest).read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    state = data.get("AppState")
    if not isinstance(state, dict):
        return None
    appid, name = state.get("appid"), state.get("name")
    if not (isinstance(appid, str) and appid.isdigit() and isinstance(name, str) and name):
        return None
    try:
        flags = int(state.get("StateFlags", "0"))
    except ValueError:
        return None
    if not flags & INSTALLED_FLAG:
        return None
    if appid in SKIPPED_APPIDS or any(word in name.lower() for word in SKIPPED_WORDS):
        return None
    return {"name": name, "appid": appid, "path": URI_PREFIX + appid}


def find_games(steam_path=None):
    """Renvoie les jeux Steam installes, tries par nom."""
    steam_path = steam_path or find_steam_path()
    if not steam_path:
        return []
    games = {}
    for folder in library_folders(steam_path):
        for manifest in sorted((folder / "steamapps").glob("appmanifest_*.acf")):
            game = read_game(manifest)
            if game:
                games[game["appid"]] = game
    return sorted(games.values(), key=lambda game: game["name"].lower())
