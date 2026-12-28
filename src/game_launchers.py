"""Detection des jeux installes via les principaux launchers (lecture seule).

Chaque detecteur lit uniquement des fichiers ou des cles de registre locaux et renvoie
des jeux sous la forme {"name", "path", "args", "source"}. Aucun compte, mot de passe
ou jeton n'est lu. Un detecteur qui ne trouve rien (launcher absent) renvoie [].

Launchers pris en charge : Steam, Epic Games, Ubisoft Connect, GOG Galaxy, Battle.net,
Riot Games, Xbox / Microsoft Store, Amazon Games.
"""

import hashlib
import json
import os
import re
import sqlite3
import string
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

import steam_library

EPIC_URI = "com.epicgames.launcher://apps/"
UBISOFT_URI = "uplay://launch/"
BATTLENET_URI = "battlenet://"
AMAZON_URI = "amazon-games://play/"
XBOX_URI = "shell:AppsFolder\\"

# Seules ces adresses peuvent etre lancees depuis la liste de l'appli.
ALLOWED_URI_PREFIXES = (
    steam_library.URI_PREFIX,
    EPIC_URI,
    UBISOFT_URI,
    BATTLENET_URI,
    AMAZON_URI,
    XBOX_URI.lower(),
)

UNINSTALL_KEYS = (
    ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ("HKLM", r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    ("HKCU", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
)

# Codes Battle.net (battlenet://CODE). Le plus long nom qui correspond l'emporte.
BATTLENET_CODES = {
    "hearthstone": "WTCG",
    "overwatch": "Pro",
    "diablo iv": "Fen",
    "diablo iii": "D3",
    "diablo ii": "OSI",
    "starcraft ii": "S2",
    "starcraft": "S1",
    "world of warcraft": "WoW",
    "warcraft iii": "W3",
    "heroes of the storm": "Hero",
}

# Produits Riot que l'on sait lancer (--launch-product=...).
RIOT_PRODUCTS = {
    "league_of_legends": "League of Legends",
    "valorant": "VALORANT",
    "bacon": "Legends of Runeterra",
}


def make_game(name, path, source, args=""):
    return {"name": name, "path": path, "args": args, "source": source}


def program_data():
    return Path(os.environ.get("ProgramData", r"C:\ProgramData"))


def fixed_drives():
    """Les disques presents (C:, D:, ...)."""
    drives = []
    for letter in string.ascii_uppercase:
        root = f"{letter}:\\"
        if os.path.exists(root):
            drives.append(Path(root))
    return drives


def read_registry_keys(root_name, subkey):
    """Lit les sous-cles d'une cle du registre : [(nom_de_cle, {valeur: donnee})].

    Renvoie [] si la cle n'existe pas (ou hors Windows)."""
    try:
        import winreg
    except ImportError:
        return []
    roots = {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}
    found = []
    try:
        parent = winreg.OpenKey(roots[root_name], subkey)
    except OSError:
        return found
    with parent:
        index = 0
        while True:
            try:
                key_name = winreg.EnumKey(parent, index)
            except OSError:
                break
            index += 1
            values = {}
            try:
                with winreg.OpenKey(parent, key_name) as child:
                    value_index = 0
                    while True:
                        try:
                            value_name, data, _kind = winreg.EnumValue(child, value_index)
                        except OSError:
                            break
                        value_index += 1
                        values[value_name] = data
            except OSError:
                continue
            found.append((key_name, values))
    return found


def uninstall_entries(registry):
    entries = []
    for root_name, subkey in UNINSTALL_KEYS:
        entries.extend(registry(root_name, subkey))
    return entries


def _text(value):
    return value if isinstance(value, str) and value else ""


# ---------------------------------------------------------------- Steam

def find_steam_games():
    return [make_game(g["name"], g["path"], "Steam") for g in steam_library.find_games()]


# ---------------------------------------------------------------- Epic Games

def find_epic_games(manifests_dir=None):
    """Lit les fichiers .item du launcher Epic (un par jeu installe)."""
    if manifests_dir:
        folder = Path(manifests_dir)
    else:
        folder = program_data() / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"
    if not folder.is_dir():
        return []
    games = []
    for item in sorted(folder.glob("*.item")):
        try:
            data = json.loads(item.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        name, app = _text(data.get("DisplayName")), _text(data.get("AppName"))
        namespace, item_id = _text(data.get("CatalogNamespace")), _text(data.get("CatalogItemId"))
        if not (name and app and namespace and item_id) or data.get("bIsIncompleteInstall"):
            continue
        main_game = _text(data.get("MainGameAppName"))
        if main_game and main_game != app:
            continue  # contenu additionnel (DLC)
        categories = data.get("AppCategories")
        if isinstance(categories, list) and "games" not in categories:
            continue  # moteur, outils...
        location = _text(data.get("InstallLocation"))
        if location and not Path(location).exists():
            continue
        target = quote(f"{namespace}:{item_id}:{app}", safe="")
        games.append(make_game(name, f"{EPIC_URI}{target}?action=launch&silent=true", "Epic Games"))
    return games


# ---------------------------------------------------------------- Ubisoft Connect

def find_ubisoft_games(registry=read_registry_keys):
    names = {}
    for key, values in uninstall_entries(registry):
        match = re.fullmatch(r"Uplay Install (\d+)", key)
        if match and _text(values.get("DisplayName")):
            names[match.group(1)] = values["DisplayName"]
    games = []
    for key, values in registry("HKLM", r"SOFTWARE\WOW6432Node\Ubisoft\Launcher\Installs"):
        folder = _text(values.get("InstallDir"))
        if not key.isdigit() or not folder or not Path(folder).is_dir():
            continue
        name = names.get(key) or Path(folder.rstrip("\\/")).name
        games.append(make_game(name, f"{UBISOFT_URI}{key}/0", "Ubisoft Connect"))
    return games


# ---------------------------------------------------------------- GOG Galaxy

def find_gog_games(registry=read_registry_keys):
    games = []
    for _key, values in registry("HKLM", r"SOFTWARE\WOW6432Node\GOG.com\Games"):
        name, exe = _text(values.get("gameName")), _text(values.get("exe"))
        if not name or not exe or not Path(exe).is_file():
            continue
        games.append(make_game(name, os.path.normpath(exe), "GOG", _text(values.get("launchParam"))))
    return games


# ---------------------------------------------------------------- Battle.net

def battlenet_code(name):
    lowered = name.lower()
    matches = [key for key in BATTLENET_CODES if lowered.startswith(key)]
    return BATTLENET_CODES[max(matches, key=len)] if matches else None


def find_battlenet_games(registry=read_registry_keys):
    games = []
    seen = set()
    for _key, values in uninstall_entries(registry):
        name, publisher = _text(values.get("DisplayName")), _text(values.get("Publisher"))
        location = _text(values.get("InstallLocation"))
        if "blizzard" not in publisher.lower() or name.lower().startswith("battle.net"):
            continue
        code = battlenet_code(name)
        if not code or not location or not Path(location).is_dir() or code in seen:
            continue
        seen.add(code)
        games.append(make_game(name, BATTLENET_URI + code, "Battle.net"))
    return games


# ---------------------------------------------------------------- Riot Games

RIOT_DEFAULT_CLIENT = r"C:\Riot Games\Riot Client\RiotClientServices.exe"


def find_riot_client(installs_file=None, default_client=RIOT_DEFAULT_CLIENT):
    """Trouve RiotClientServices.exe, ou None."""
    file = Path(installs_file) if installs_file else program_data() / "Riot Games" / "RiotClientInstalls.json"
    candidates = []
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            candidates += [data.get("rc_default"), data.get("rc_live")]
    except (OSError, ValueError):
        pass
    candidates.append(str(default_client))
    for candidate in candidates:
        if isinstance(candidate, str) and candidate and Path(candidate).is_file():
            return Path(os.path.normpath(candidate))
    return None


def _yaml_value(file, key):
    """Valeur simple d'une ligne `cle: "valeur"` dans un fichier YAML."""
    try:
        text = file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    match = re.search(rf'^{re.escape(key)}:\s*"?([^"\r\n]*)"?\s*$', text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def find_riot_games(metadata_dir=None, installs_file=None, default_client=RIOT_DEFAULT_CLIENT):
    metadata = Path(metadata_dir) if metadata_dir else program_data() / "Riot Games" / "Metadata"
    client = find_riot_client(installs_file, default_client)
    if client is None or not metadata.is_dir():
        return []
    games = []
    for settings in sorted(metadata.glob("*/*.product_settings.yaml")):
        stem = settings.name[: -len(".product_settings.yaml")]
        product, _dot, patchline = stem.partition(".")
        if product not in RIOT_PRODUCTS:
            continue
        install = _yaml_value(settings, "product_install_full_path")
        if not install or not Path(install).is_dir():
            continue
        args = f"--launch-product={product} --launch-patchline={patchline or 'live'}"
        games.append(make_game(RIOT_PRODUCTS[product], str(client), "Riot Games", args))
    return games


# ---------------------------------------------------------------- Xbox / Microsoft Store

def package_family_hash(publisher):
    """Suffixe du nom de famille d'un paquet Windows (ex. 8wekyb3d8bbwe), calcule
    a partir de l'editeur : 8 premiers octets du SHA-256, en base 32 Windows."""
    digest = hashlib.sha256(publisher.encode("utf-16-le")).digest()[:8]
    bits = "".join(f"{byte:08b}" for byte in digest) + "0"
    alphabet = "0123456789abcdefghjkmnpqrstvwxyz"
    return "".join(alphabet[int(bits[i : i + 5], 2)] for i in range(0, 65, 5))


def _read_appx_manifest(manifest):
    try:
        root = ET.parse(manifest).getroot()
    except (OSError, ET.ParseError):
        return None
    identity = application = None
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "Identity" and identity is None:
            identity = element
        elif tag == "Application" and application is None:
            application = element
    if identity is None or application is None:
        return None
    name, publisher = identity.get("Name"), identity.get("Publisher")
    app_id = application.get("Id")
    if not (name and publisher and app_id):
        return None
    return name, publisher, app_id


def find_xbox_games(drives=None):
    games = []
    for drive in drives if drives is not None else fixed_drives():
        root = Path(drive) / "XboxGames"
        if not root.is_dir():
            continue
        for folder in sorted(path for path in root.iterdir() if path.is_dir()):
            parsed = _read_appx_manifest(folder / "Content" / "appxmanifest.xml")
            if parsed is None:
                continue
            package, publisher, app_id = parsed
            aumid = f"{package}_{package_family_hash(publisher)}!{app_id}"
            games.append(make_game(folder.name, XBOX_URI + aumid, "Xbox"))
    return games


# ---------------------------------------------------------------- Amazon Games

def find_amazon_games(database=None):
    if database:
        db_file = Path(database)
    else:
        base = Path(os.environ.get("LOCALAPPDATA", ""))
        db_file = base / "Amazon Games" / "Data" / "Games" / "Sql" / "GameInstallInfo.sqlite"
    if not db_file.is_file():
        return []
    games = []
    try:
        connection = sqlite3.connect(f"{db_file.as_uri()}?mode=ro", uri=True)
        try:
            rows = connection.execute(
                "SELECT Id, ProductTitle, InstallDirectory, Installed FROM DbSet"
            ).fetchall()
        finally:
            connection.close()
    except sqlite3.Error:
        return []
    for game_id, title, folder, installed in rows:
        if installed and _text(game_id) and _text(title) and _text(folder) and Path(folder).is_dir():
            games.append(make_game(title, AMAZON_URI + game_id, "Amazon Games"))
    return games


# ---------------------------------------------------------------- Tout detecter

DETECTORS = (
    ("Steam", find_steam_games),
    ("Epic Games", find_epic_games),
    ("Ubisoft Connect", find_ubisoft_games),
    ("GOG", find_gog_games),
    ("Battle.net", find_battlenet_games),
    ("Riot Games", find_riot_games),
    ("Xbox", find_xbox_games),
    ("Amazon Games", find_amazon_games),
)


def find_games_by_launcher(detectors=None):
    """Lance tous les detecteurs. Renvoie une liste de (launcher, jeux, erreur).

    Chaque launcher apparait, meme sans jeu (jeux = []). Si le detecteur plante,
    erreur contient le message, sinon None. Un detecteur qui plante n'empeche
    pas les autres de fonctionner."""
    sections = []
    for label, detector in detectors if detectors is not None else DETECTORS:
        try:
            games = sorted(detector(), key=lambda game: game["name"].lower())
            sections.append((label, games, None))
        except Exception as error:  # un launcher casse ne doit pas bloquer les autres
            sections.append((label, [], str(error)))
    return sections


def find_all_games(detectors=None):
    """Comme find_games_by_launcher, mais a plat. Renvoie (jeux, erreurs)."""
    games = []
    errors = []
    for label, found, error in find_games_by_launcher(detectors):
        games.extend(found)
        if error:
            errors.append(f"{label} : {error}")
    return games, errors
