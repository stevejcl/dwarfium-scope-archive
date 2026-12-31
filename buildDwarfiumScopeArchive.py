import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
import os
import platform

# correction for Pyinstaller Error
import astroquery
from pathlib import Path
astroquery_dir = Path(astroquery.__file__).parent
citation_path = astroquery_dir / "CITATION"

sep = os.pathsep  # Cross-platform separator: ; on Windows, : on Unix/macOS

extra_data = [
    f"{citation_path}{sep}astroquery",
    f"astroquery/simbad/data/query_criteria_fields.json{sep}astroquery/simbad/data",
    # Bright Star Catalogue of the mosaic by astrometry (api/mosaic_wcs.py)
    f"assets/catalog/bsc5_radec.csv{sep}assets/catalog",
    # Aladin Lite, self-hosted: the CDS (Strasbourg) servers can be down
    # (components/sky_map_wcs.py serves it at /aladin)
    f"assets/aladin{sep}assets/aladin"
    #    f"tools{sep}tools",
]

# pySiril (Explore's automatic photometry, api/photometry_auto.py): its lib/
# modules are imported by their bare names from its folder, which PyInstaller
# doesn't follow - the package's folder shipped as it is
import importlib.util as _ilu
_pysiril = _ilu.find_spec("pysiril")
if _pysiril and _pysiril.origin:
    extra_data.append(f"{Path(_pysiril.origin).parent}{sep}pysiril")
else:
    print("WARNING: pysiril not installed - no automatic photometry in this build")
   
APP_NAME = "DwarfiumScopeArchive"
ICON_NAME = "DwarfiumScopeArchive.ico"
SOURCE_FILE = "dwarfium_scope_archive.py"
DIST_DIR = Path("dist")
BUILD_DIR = Path("build")
IMAGE_DIR = Path("image")
DIST_IMAGE_DIR      = DIST_DIR / "image"
DIST_DB_DIR         = DIST_DIR / "db"
DIST_LOCALES_DIR    = DIST_DIR / "components" / "locales"
DIST_MUSIC_DIR      = DIST_DIR / "assets" / "music"
DIST_HELP_LOCALES_DIR = DIST_DIR / "components" / "help_locales"
#DIST_TOOLS_DIR       = DIST_DIR / "tools"

print("Current working directory:", os.getcwd())

# Step 1 – Clean old build folders
for folder in [DIST_DIR, BUILD_DIR]:
    if folder.exists():
        print(f"Removing {folder}...")
        shutil.rmtree(folder)

# Step 1b – Extract version from CHANGELOG.md and write version.py
import re
version_str = "Unknown"
try:
    with open("CHANGELOG.md", "r", encoding="utf-8") as f:
        for line in f:
            m = re.search(r"\[V?([\d.]+[a-z]?)\]", line)
            if m:
                version_str = m.group(1)
                break
except Exception:
    pass

with open("version.py", "w", encoding="utf-8") as f:
    f.write(f'APP_VERSION = "{version_str}"\n')
print(f"Version extracted: {version_str}")

# Step 2 – Run PyInstaller, as nicegui-pack does: it has no option to add modules, and
# hides a failed build
print("Building executable...")

import nicegui
extra_data.append(f"{Path(nicegui.__file__).parent}{sep}nicegui")

subprocess.run([
    sys.executable, "-m", "PyInstaller",
    "--onefile",
    "--windowed",
    "--icon", ICON_NAME,
    "--name", APP_NAME,
    # asyncssh (2.25+) loads some of its modules by name, which PyInstaller doesn't follow,
    # and the list changes with its versions: all of them ("No module named 'asyncssh.hybrid'")
    "--collect-submodules", "asyncssh",
    *[arg for data in extra_data for arg in ["--add-data", data]],
    SOURCE_FILE
], check=True)

# Step 3 – Copy additional files into dist
print("Copying extra files into dist...")

# Create the folders dist/image and dist/db if they don't exist
DIST_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
DIST_DB_DIR.mkdir(parents=True, exist_ok=True)

# Copy all .png files from the current folder to dist/image
for png_file in IMAGE_DIR.glob("*.png"):
    dest = DIST_IMAGE_DIR / png_file.name
    print(f"Copying {png_file} to {dest}")
    shutil.copy2(png_file, dest)

# Copy all .jpg files from the current folder to dist/image
for jpg_file in IMAGE_DIR.glob("*.jpg"):
    dest = DIST_IMAGE_DIR / jpg_file.name
    print(f"Copying {jpg_file} to {dest}")
    shutil.copy2(jpg_file, dest)

# Copy the dso_catalog.json file into dist/db
src_json = Path("db") / "dso_catalog.json"
dest_json = DIST_DB_DIR / "dso_catalog.json"

if src_json.exists():
    print(f"Copying {src_json} to {dest_json}")
    shutil.copy2(src_json, dest_json)
else:
    print(f"Warning: {src_json} does not exist, skipping.")

# Copy locale files into dist/components/locales/ (required for i18n)
DIST_LOCALES_DIR.mkdir(parents=True, exist_ok=True)
for locale_file in Path("components/locales").glob("*.py"):
    dest = DIST_LOCALES_DIR / locale_file.name
    print(f"Copying {locale_file} to {dest}")
    shutil.copy2(locale_file, dest)

# Copy help locale files into dist/components/help_locales/
DIST_HELP_LOCALES_DIR.mkdir(parents=True, exist_ok=True)
for locale_file in Path("components/help_locales").glob("*.py"):
    dest = DIST_HELP_LOCALES_DIR / locale_file.name
    print(f"Copying {locale_file} to {dest}")
    shutil.copy2(locale_file, dest)

# Copy the Linux astrometry.net installer (Settings → "Install solve-field locally")
DIST_ASTROMETRY_DIR = DIST_DIR / "extern" / "linux" / "astrometry"
DIST_ASTROMETRY_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2("extern/linux/astrometry/install_astrometry.sh", DIST_ASTROMETRY_DIR / "install_astrometry.sh")

# Copy the Siril script (Dwarfium Archive Selector: Prepare for Siril's
# stacking, photometry) into dist/extern/ - it runs inside Siril, not in the
# .exe: the user copies it into Siril's scripts folder (user-reported Oct
# 2026: missing from the release, only in the source)
DIST_EXTERN_DIR = DIST_DIR / "extern"
DIST_EXTERN_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2("extern/Dwarfium_archive_selector.py", DIST_EXTERN_DIR / "Dwarfium_archive_selector.py")

# Copy assets/music/ into dist/assets/music/
DIST_MUSIC_DIR.mkdir(parents=True, exist_ok=True)
for music_file in Path("assets/music").glob("*"):
    if music_file.is_file():
        dest = DIST_MUSIC_DIR / music_file.name
        print(f"Copying {music_file} to {dest}")
        shutil.copy2(music_file, dest)

# Copy assets/aladin/ into dist/assets/aladin/: Aladin Lite as a separate file, with
# its licenses (LGPL-3.0 + GPL-3.0), so that it can be replaced by a modified version
# (the app looks there first - components/sky_link.py aladin_dir)
DIST_ALADIN_DIR = DIST_DIR / "assets" / "aladin"
DIST_ALADIN_DIR.mkdir(parents=True, exist_ok=True)
for aladin_file in Path("assets/aladin").glob("*"):
   if aladin_file.is_file():
       dest = DIST_ALADIN_DIR / aladin_file.name
       print(f"Copying {aladin_file} to {dest}")
       shutil.copy2(aladin_file, dest)

# Copy tools/ into dist/tools/ (quality_scan, skybot_scan, etc.)
#DIST_TOOLS_DIR = DIST_DIR / "tools"
#DIST_TOOLS_DIR.mkdir(parents=True, exist_ok=True)
# Ensure __init__.py exists for package import
#tools_init = Path("tools") / "__init__.py"
#if not tools_init.exists():
#    tools_init.write_text("# tools package\n")
#for tool_file in Path("tools").glob("*.py"):
#    dest = DIST_TOOLS_DIR / tool_file.name
#    print(f"Copying {tool_file} to {dest}")
#    shutil.copy2(tool_file, dest)

# Copy .bat launchers into dist/ root
#for bat_file in Path(".").glob("*.bat"):
#    dest = DIST_DIR / bat_file.name
#    print(f"Copying {bat_file} to {dest}")
#    shutil.copy2(bat_file, dest)

# Step 3b – Build CLI tools as standalone console executables
print("Building CLI tools...")

cli_tools = [
    ("tools/quality_scan.py",  "quality_scan"),
    ("tools/skybot_scan.py",   "skybot_scan"),
    ("tools/astrometry_scan.py",   "astrometry_scan"),
]

# CLI tools only need astroquery CITATION + api/ and tools/ — not the full extra_data
import astroquery as _aq
_aq_citation = str(Path(_aq.__file__).parent / "CITATION")
_aq_simbad   = str(Path(_aq.__file__).parent / "simbad" / "data" / "query_criteria_fields.json")

# Use absolute paths — pyinstaller resolves relative paths from --workpath, not cwd
_root = Path(os.getcwd()).resolve()
cli_extra_data = [
    f"{_aq_citation}{sep}astroquery",
    f"{_aq_simbad}{sep}astroquery/simbad/data",
    f"{_root / 'api'}{sep}api",
    f"{_root / 'tools'}{sep}tools",
    f"{_root / 'components'}{sep}components",
    f"{_root / 'db'}{sep}db",
]

for source, name in cli_tools:
    print(f"  Building {name}.exe...")
    subprocess.run([
        "pyinstaller",
        "--onefile",
        "--console",
        "--name", name,
        "--distpath", str(DIST_DIR),
        "--workpath", str(BUILD_DIR / name),
        "--specpath", str(BUILD_DIR / name),
        "--noconfirm",
        *[arg for data in cli_extra_data for arg in ["--add-data", data]],
        source,
    ], check=True)
    print(f"  {name}.exe built to {DIST_DIR / name}.exe")

# Step 4 – Zip everything in dist
import platform
suffix = os.environ.get("RUNNER_OS", "unknown")  # Windows, Linux, macOS
zip_path = Path(f"{APP_NAME}-{suffix}.zip")
print(f"Creating archive {zip_path}...")

with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
    for path in DIST_DIR.rglob("*"):
        arcname = path.relative_to(DIST_DIR)
        zipf.write(path, arcname)

print("Build and packaging complete.")