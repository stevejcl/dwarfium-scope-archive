"""
(c) 2026, Stefan Schmidt-Bilkenroth
SPDX-License-Identifier: GPL-3.0-or-later

Dwarfium Session Selector
Version 1.0.7
"""

"""
ChangeLog:
    0.9.0   initial release, beta state for gathering feedback
    1.0.0   add Dwarfium Scope Archive scripts compatibility
    1.0.1   add photometry option (variable star light curve), by Dwarfium Scope Archive
    1.0.2   respect default directories for flat and bias data, by Dwarfium Scope Archive
    1.0.3   Change Dwarf OBS Date to UTC, using the session site's timezone (else this PC's) for its offset
    1.0.4   photometry: option to include the frames the DWARF rejected (failed_), flagged in the CSV;
            failed frames only: left out when their background is above 2 x the median of the others'
    1.0.5   HaRGB combination: alignment chosen on the lights' real size / plate scale (same Dwarf:
            star registration, Mini + D3: plate solve), Ha and OIII aligned together, each channel
            stretched before the blend: R = max(Astro_R, Ha x gain), G += OIII x a, B += OIII x b
            (a, b in the window), optional StarNet star separation (stars back by screen blend)
            filters holding several instruments (D3 + Mini) are split into one stack per instrument
            Standalone Version: Support photometry from a session folder, can add flat and dark files manually
    1.0.6   The "Build failed" message now shows the failed command or step, its error and the log location
            Choosing an archive no longer stops on sessions with an incomplete shotsInfo.json
    1.0.7   HaRGB from raw Duo-Band lights: the Ha and OIII stacks (one layer) are aligned with the colour
            broadband stack as 3-layer images (Siril's register stopped: "number of layers (1) is not
            consistent with sequence (3)")
            Raw Duo-Band lights: Ha extracted at the size of the OIII (it was half of it, and the HOO
            combination stopped: "Image must all have the same dimensions")
"""

from genericpath import exists

try:
    import sirilpy as s
    from sirilpy import LogColor
    HEADLESS = False
except ImportError:
    # Imported by Scope Archive (its automatic photometry, Siril driven
    # through pySiril - user-asked Oct 2026): the functions and ScriptRunner
    # only, without sirilpy nor Qt
    import types

    class _SirilError(Exception):
        pass

    class _CommandError(_SirilError):
        pass

    class _SirilConnectionError(_SirilError):
        pass

    s = types.SimpleNamespace(SirilError=_SirilError, CommandError=_CommandError,
                              SirilConnectionError=_SirilConnectionError,
                              ensure_installed=lambda packages: None)
    LogColor = types.SimpleNamespace(DEFAULT=None, RED=None, SALMON=None, GREEN=None, BLUE=None)
    HEADLESS = True

if not HEADLESS:
    s.ensure_installed(["PyQt6"])

import csv
import json
import os
import re
import shlex
import shutil
import sys
import zipfile
from datetime import datetime, timedelta

try:
    from PyQt6.QtCore import Qt, QThread, pyqtSignal
    from PyQt6.QtGui import QPixmap
    from PyQt6.QtWidgets import (
        QAbstractItemView,
        QApplication,
        QCheckBox,
        QDialog,
        QDoubleSpinBox,
        QFileDialog,
        QGroupBox,
        QHBoxLayout,
        QInputDialog,
        QLabel,
        QListWidget,
        QMainWindow,
        QMessageBox,
        QProgressBar,
        QPushButton,
        QSpinBox,
        QTextEdit,
        QVBoxLayout,
        QWidget,
    )
except ImportError:   # Scope Archive (HEADLESS): the classes defined, never shown
    QThread = QMainWindow = object
    Qt = QPixmap = None
    def pyqtSignal(*args, **kwargs):
        return None
    QAbstractItemView = None
    QApplication = None
    QCheckBox = None
    QDialog = None
    QDoubleSpinBox = None
    QFileDialog = None
    QGroupBox = None
    QHBoxLayout = None
    QInputDialog = None
    QLabel = None
    QListWidget = None
    QMessageBox = None
    QProgressBar = None
    QPushButton = None
    QSpinBox = None
    QTextEdit = None
    QVBoxLayout = None
    QWidget = None

APP_NAME = "Dwarfium Archive Selector"
VERSION = "1.0.7"
BUILD = "20261230"
AUTHOR = "Stefan Schmidt-Bilkenroth"

PRESET_FILE = "dwarfium-archive-select.json"
PRESET_JSON = """
{
    "archive_dir": null
}
"""

HELP_MD = """
## Help for Dwarfium Archive Selector

>This script is for convenience when preparing processing sessions shot
with smart telescopes made by Dwarf Lab. Its intention is, to ease preparation
of light images for stacking inside Siril.
The script assumes, that the Archive is organized the same way as on the
Dwwarf Lab devices. This can be achieved by either using tool like `rsync`
to archive the sessions or by using **Dwarfium Scope Archive**, which is my
recommendation. Thanks to JC. Lesaint for his tool.

### Step 1: Select the Folder containing your archived Dwarf session

>Click the button `Change` and use the File Selector Dialog to chose
the **Astronomy** folder containing all the Dwarf Sessions you have collected.
After choosing a folder, the path to the folder is shown in green color.
The folder is saved in the preferences of the script (in Siril preferences folder)
When the path to the Archive is shown in red color, the path is not available.
This can happen, when the Archive is located on an external drive and this one
is not connected, when the script is started.

>With the `Refresh` button you can trigger to scan the archive once again
in case you have added or removed sessions in the archive, after the script
was already started

>You can't change the Siril Home directory within this script, the path is
only shown for your information.

### Step 2: Select the Target in the left panel

>After choosing an Archive folder, the script will parse the file tree inside
the archive and gather information for all sessions found in the Archive.
The folder names inside the archive are parsed based on the naming pattern used
by Dwarf Lab when storing sessions onto their devices.
The script also inspects the `shotsinfo.json` file inside each session for
additional information (number of stacked images, filter selection, ...)

>All the targets, based on the Dwarf Lab naming schema, found in these sessions
are then displayed in the left panel. Ths number of session found for each target
is shown in parenthesis.

>It can happen, that some folder names with sessions do not match the naming
schema. These are ignored by the script but you can check the Siril Log for
more information.

>MegaStack sessions are ignored, as they do not contain indiviudal image, only
the result of the MegaStack processing. Check the Siril Log for more information.

### Step 3: Select the Sessions in the right panel

>After chosing a target in the left panel the right panel shows all sessions
on this target with session start date, number of stacked images, exposre time,
gain and filter.

>In the right pane you can chose one or more sessions. In the bottom the number
of selected images updates accordingly and is showing the total count of images
across the selected sessions.

### Step 4: Copy the lights from the selected sessions

>When you have at least selected one session with at least 1 image, the `Copy`
Button gets enabled. When you are happy with your selection, click on the
`Copy` button.

>The script will check if there are any images in the lights folder inside
the current Siril Home and if necessary ask for confirmation to delete them.
Also the `process` folder in Siril Home is deleted.

>Then it will start to copy all the images of the selected session from the
Archive into the new "lights" folder inside Siril home.
>This can take a while, but the progress of these file copy operation is
shown next to the `Copy` button.

### Step 5: Close the script window and continue your workflow

>After copying the files is completed you can close the script and
continue your workflow.

### ToDos:
- add safeguards around file operations
- move archive scan to background thread, be more responsive on slower systems
- proper handling of Mosaic sessions

### Caveats
>This script is provided as is and the Author takes now liability on its
functionality and any damage or loss of data when using the script.

### Legal Information:

**Author**: Stefan Schmidt-Bilkenroth

For suggestions, support and issues feel free to contact me:

>facebook: `https://www.facebook.com/stefan.ssb`

>mastodon: `https://gruene.social/@ssb`

>e-mail: `ssb@mac.com`

(c) 2026, Stefan Schmidt-Bilkenroth

SPDX-License-Identifier: GPL-3.0-or-later
"""

# ── photometry helpers ────────────────────────────────────────────────────
_FITS_BLOCK = 2880

# Older DWARF II firmware wrote no FOCALLEN / XPIXSZ in its tele FITS (2.2.18
# does: 100 mm, 1.45 um, Sep 2026): plate scale (arcsec/px at the
# FITS resolution) by image width, as Dwarfium Scope Archive's
# api/astrometry_resolver.py - 3840 px upscaled, 1920 px binned, 1928/1932 native
_D2_PLATE_SCALE_BY_WIDTH = {3840: 3.01, 1920: 6.02, 1928: 5.98, 1932: 5.98}
_D2_TELE_FOCAL_MM = 100.0


def read_fits_cards(path):
    """The primary header's cards of a FITS file: list of (offset, key,
    value, comment), value without quotes for strings. Reads the header
    blocks only, no image data (no astropy in Siril's Python)."""
    cards = []
    with open(path, "rb") as f:
        offset = 0
        while True:
            block = f.read(_FITS_BLOCK)
            if len(block) < _FITS_BLOCK:
                return cards
            for i in range(0, _FITS_BLOCK, 80):
                card = block[i:i + 80].decode("ascii", errors="replace")
                key = card[:8].strip()
                if key == "END":
                    return cards
                value, comment = "", ""
                if card[8:10] == "= ":
                    rest = card[10:]
                    if rest.lstrip().startswith("'"):
                        start = rest.index("'") + 1
                        end = rest.find("'", start)
                        while end != -1 and rest[end + 1:end + 2] == "'":  # '' escape
                            end = rest.find("'", end + 2)
                        value = rest[start:end].replace("''", "'").rstrip() if end != -1 else rest[start:]
                        comment = rest[end + 1:].partition("/")[2].strip() if end != -1 else ""
                    else:
                        value, _, comment = rest.partition("/")
                        value, comment = value.strip(), comment.strip()
                cards.append((offset + i, key, value, comment))
            offset += _FITS_BLOCK


def local_utc_offset_hours(date_obs):
    """This PC's UTC offset in hours at the wall-clock time date_obs (an ISO
    string), daylight saving time included; 0.0 when not readable."""
    try:
        local = datetime.fromisoformat(str(date_obs).strip().replace("Z", ""))
        return local.astimezone().utcoffset().total_seconds() / 3600.0
    except (ValueError, OverflowError, OSError, AttributeError):
        return 0.0


def site_utc_offset_hours(date_obs, tz_name):
    """UTC offset in hours, daylight saving time included, of the IANA zone
    tz_name (the session's site, ObservationLocation.timezone) at the
    wall-clock time date_obs; None when the zone is empty or unknown (no
    tzdata on Windows...) or the date unreadable - the caller then uses this
    PC's. Standalone on purpose: this script runs inside Siril, apart from
    the app (same logic as api/site_time.utc_offset_hours)."""
    tz_name = (tz_name or "").strip() if isinstance(tz_name, str) else ""
    if not tz_name:
        return None
    try:
        import zoneinfo
        zone = zoneinfo.ZoneInfo(tz_name)
        local = datetime.fromisoformat(str(date_obs).strip().replace("Z", ""))
        return local.replace(tzinfo=zone).utcoffset().total_seconds() / 3600.0
    except (ImportError, ValueError, OverflowError, OSError, AttributeError, KeyError):
        return None   # ZoneInfoNotFoundError is a KeyError


def fix_dwarf_date_obs(path):
    """The DWARF writes DATE-OBS as the END of the exposure (its comment says
    so), while Siril takes it as the start and adds half the exposure for the
    light curve's time: shift it back by EXPTIME, in place - only on the
    copies in Siril's lights/ folder. Returns True when changed (a file
    already fixed, or a DATE-OBS not marked as end of exposure, is kept)."""
    cards = read_fits_cards(path)
    by_key = {key: (offset, value, comment) for offset, key, value, comment in cards}
    if "DATE-OBS" not in by_key or "EXPTIME" not in by_key:
        return False
    offset, value, comment = by_key["DATE-OBS"]
    if "end of exposure" not in comment.lower():
        return False
    try:
        end = datetime.fromisoformat(value.strip().replace("Z", ""))
        start = end - timedelta(seconds=float(by_key["EXPTIME"][1]))
    except ValueError:
        return False
    card = f"DATE-OBS= '{start.isoformat(timespec='milliseconds')}' / Time start of exposure (end - EXPTIME)"
    with open(path, "r+b") as f:
        f.seek(offset)
        f.write(card.ljust(80)[:80].encode("ascii"))
    return True


# The DWARF's raw FITS are 16-bit files holding 12-bit data (saturated at 4095
# - a DWARF 3 sub, Oct 2026) while Siril's photometry takes a star as
# saturated above 60000 ADU by default: stars above this level, a bit under
# 4095 minus the dark level, are left out
_DWARF_12BIT_MAX = 4095
# Longest exposure a model allows, when shorter than what the star could take
# (user-reported Oct 2026: 15 s at most on a DWARF II)
_MAX_EXPOSURE_BY_TELESCOP = {"DWARFII": 15.0}
# Not linear well before 4095: on the user's HD 216964 session (Oct 2026) the
# target came out 0.04 mag fainter with its peak at 3300 - 3700 ADU than
# under 3000 (3700 before)
_DWARF_12BIT_PHOT_MAX = 3300


def fits_data_max(path):
    """Highest pixel value of a 2-D 16-bit FITS (BZERO applied), None when
    not readable (numpy missing, another format)."""
    try:
        import numpy as np
    except ImportError:
        return None
    cards = {key: value for _, key, value, _ in read_fits_cards(path)}
    try:
        if int(cards.get("BITPIX", 0)) != 16 or int(cards.get("NAXIS", 0)) != 2:
            return None
        width, height = int(cards["NAXIS1"]), int(cards["NAXIS2"])
        bzero = float(cards.get("BZERO", 0) or 0)
    except (KeyError, ValueError):
        return None
    with open(path, "rb") as f:
        header_blocks = 0
        while True:
            block = f.read(_FITS_BLOCK)
            if len(block) < _FITS_BLOCK:
                return None
            header_blocks += 1
            if any(block[i:i + 8] == b"END     " for i in range(0, _FITS_BLOCK, 80)):
                break
    data = np.fromfile(path, dtype=">i2", count=width * height, offset=header_blocks * _FITS_BLOCK)
    return float(data.max()) + bzero if data.size else None


_VSX_URL = "https://www.aavso.org/vsx/index.php"
_VSX_HEADERS = {"User-Agent": "Dwarfium-Archive-Selector (Siril script)", "Accept": "application/json"}


def _vsx_object(name, timeout):
    """VSX's "VSXObject" for the star ({} when unknown). requests when
    Siril's Python has it, else urllib with a User-Agent and certifi's
    certificates when there (user-reported Oct 2026: "Not found in VSX" from
    Siril while Astro Dwarf Session - requests - found DY Peg). Raises on a
    network / HTTP error."""
    import json as _json
    params = {"view": "api.object", "format": "json", "ident": name}
    try:
        import requests
    except ImportError:
        requests = None
    if requests is not None:
        response = requests.get(_VSX_URL, params=params, headers=_VSX_HEADERS, timeout=timeout)
        response.raise_for_status()
        payload = response.json() if response.content.strip() else {}
    else:
        import ssl
        import urllib.parse
        import urllib.request
        try:
            import certifi
            context = ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            context = ssl.create_default_context()
        request = urllib.request.Request(_VSX_URL + "?" + urllib.parse.urlencode(params), headers=_VSX_HEADERS)
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            body = response.read().decode("utf-8", "replace").strip()
        payload = _json.loads(body) if body else {}
    return (payload.get("VSXObject") if isinstance(payload, dict) else None) or {}


def _header_center(cards):
    """(ra, dec) of the header's pointing in degrees, None when missing or
    0, 0 (a session without a target)."""
    try:
        ra, dec = float(cards.get("RA") or 0), float(cards.get("DEC") or 0)
    except (TypeError, ValueError):
        return None
    return None if ra == 0 and dec == 0 else (ra, dec)


def vsx_star(name, timeout=10, errors=None):
    """{"type", "max", "min", "amplitude", "ra", "dec", "period", "epoch"} of
    a variable star from AAVSO's VSX
    (user-requested Oct 2026: the exposure check's amplitude was an eclipse
    depth of 1 mag, DY Peg - a pulsating star - varies by about 0.6), None
    when not found or offline. "amplitude" in the same band as max/min, None
    when min is itself an amplitude ("(0.6)") or missing. errors: why it
    failed appended to it ("not in VSX", or the network error)."""
    try:
        obj = _vsx_object(name, timeout)
    except Exception as e:
        if errors is not None:
            errors.append(f"{type(e).__name__}: {e}"[:200])
        return None
    if not obj:
        if errors is not None:
            errors.append("not in VSX")
        return None

    def _mag(text):
        m = re.match(r"\s*([\d.]+)", str(text or ""))
        return float(m.group(1)) if m else None

    def _signed(text):
        m = re.match(r"\s*([+-]?[\d.]+)", str(text or ""))
        return float(m.group(1)) if m else None

    max_mag, min_text = _mag(obj.get("MaxMag")), str(obj.get("MinMag") or "")
    min_mag = None if min_text.strip().startswith("(") else _mag(min_text)
    amplitude = (min_mag - max_mag) if max_mag is not None and min_mag is not None else None
    if amplitude is None and min_text.strip().startswith("("):
        amplitude = _mag(min_text.strip()[1:])   # "(0.6)": given as an amplitude
    return {"type": obj.get("VariabilityType") or "", "max": max_mag, "min": min_mag,
            "amplitude": amplitude if amplitude and amplitude > 0 else None,
            "ra": _mag(obj.get("RA2000")), "dec": _signed(obj.get("Declination2000")),
            # its elements: the epoch of a maximum (pulsating star) or of a
            # primary minimum (eclipsing binary), HJD
            "period": _mag(obj.get("Period")), "epoch": _mag(obj.get("Epoch"))}


def user_elements(name):
    """{"period", "epoch", "type"} the user typed in for this star in Astro
    Dwarf Session's eclipsing binaries (user-asked Oct 2026: RZ Dra's VSX
    elements of 1979 put its minimum 2 h early, the Krakow up-to-date ones
    right) - its star_elements.json in the user folder (~/.astro_dwarf_session,
    ASTRO_DWARF_USER_DIR) - or None."""
    from pathlib import Path
    folder = os.environ.get("ASTRO_DWARF_USER_DIR") or str(Path.home() / ".astro_dwarf_session")
    try:
        with open(os.path.join(folder, "star_elements.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None

    def key(text):
        return re.sub(r"[^0-9a-z]", "", simbad_name(text or "").lower())

    wanted = key(name)
    for entry in data.values():
        if isinstance(entry, dict) and key(entry.get("name")) == wanted:
            try:
                return {"period": float(entry["period_d"]), "epoch": float(entry["epoch_hjd"]),
                        "type": entry.get("vartype") or ""}
            except (KeyError, TypeError, ValueError):
                return None
    return None


def moon_at(when_utc, ra, dec):
    """(illuminated fraction 0-1, separation from ra/dec in degrees) of the
    Moon at an astropy Time (geocentric: a degree off at most) - its light
    raises the sky background (user's DY Peg test at full Moon, Oct 2026)."""
    import math
    import warnings
    from astropy.coordinates import SkyCoord, get_body
    import astropy.units as u
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        moon = get_body("moon", when_utc)
        sun = get_body("sun", when_utc)
        elongation = sun.separation(moon).rad
        separation = moon.separation(SkyCoord(ra * u.deg, dec * u.deg)).deg
    return (1 - math.cos(elongation)) / 2, float(separation)


def measure_star(data, wcs, ra, dec, **kwargs):
    """(peak, background, S/N) of the star at ra/dec, None when not found -
    see _star_measure()."""
    m = _star_measure(data, wcs, ra, dec, **kwargs)
    return None if m is None else (m[0], m[1], m[2] / m[3] if m[3] > 0 else 0.0)


def _star_measure(data, wcs, ra, dec, search_r=3, peak_r=3, aperture_r=4, annulus=(12, 20), radii=None):
    """(peak, background, flux, noise) in ADU of the star at ra/dec in a plate solved
    image (numpy array + astropy WCS), None when out of the field or not
    detected (peak under 5 sigma of the background, or a lone hot pixel). Measured here rather than
    through Siril's selection functions, whose pixel coordinates didn't match
    radec2pix's on a real test (Oct 2026). The star is the brightest pixel
    within search_r of its computed position - Siril's solution (SIP) put the
    stars of a real frame within 0.5 px, a wider search took a fainter
    comparison star's neighbour 9 px away instead; peak:
    the brightest pixel within peak_r of it (a fitted Gaussian is a third
    lower on these sharp stars); S/N of an aperture_r aperture, background
    from the annulus, a gain of 1 e-/ADU assumed for the star's own noise
    (an estimate). radii: several circles at once - {radius: (peak,
    background, flux, noise)}, the same star and background for each
    (choose_aperture())."""
    import numpy as np
    height, width = data.shape
    x, y = wcs.world_to_pixel_values(ra, dec)
    x, y = float(x), float(y)
    if not (0 <= x < width and 0 <= y < height):
        return None

    def _cut(cx, cy, r):
        x0, x1 = max(0, int(round(cx)) - r), min(width, int(round(cx)) + r + 1)
        y0, y1 = max(0, int(round(cy)) - r), min(height, int(round(cy)) + r + 1)
        return data[y0:y1, x0:x1], x0, y0

    box, x0, y0 = _cut(x, y, search_r)
    if box.size < 9:
        return None
    # Brightest 3x3 mean, so a hot pixel alone is not taken for the star
    padded = np.pad(box, 1, mode="edge")
    smooth = sum(padded[dy:dy + box.shape[0], dx:dx + box.shape[1]] for dy in range(3) for dx in range(3)) / 9.0
    iy, ix = np.unravel_index(np.argmax(smooth), smooth.shape)
    cx, cy = x0 + ix, y0 + iy

    r_out = annulus[1]
    cut, x0, y0 = _cut(cx, cy, r_out)
    gy, gx = np.mgrid[y0:y0 + cut.shape[0], x0:x0 + cut.shape[1]]
    dist = np.hypot(gx - cx, gy - cy)
    ring = cut[(dist >= annulus[0]) & (dist <= annulus[1])]
    if ring.size < 20:
        return None
    background = float(np.median(ring))
    sigma = float(1.4826 * np.median(np.abs(ring - background)))
    peak = float(cut[dist <= peak_r].max())
    # A star: several pixels well above the background, not a lone hot pixel
    if sigma <= 0 or peak - background < 5 * sigma or (cut[dist <= 1.5] > background + 3 * sigma).sum() < 3:
        return None
    def _in(r):
        aperture = cut[dist <= r]
        flux = float((aperture - background).sum())
        return peak, background, flux, (aperture.size * sigma ** 2 + max(flux, 0.0)) ** 0.5

    if radii is not None:
        return {r: _in(r) for r in radii}
    return _in(aperture_r)


_MIN_STAR_PIXELS = 6     # pixels 3 sigma above the background
_MIN_STAR_FWHM = 1.2     # px: thinner is a hot pixel, not a star


def shape_at(data, cx, cy, r=8, annulus=(12, 20), min_snr=10):
    """(FWHM in px, roundness - minor / major axis, 1 round -, peak) of the
    star near pixel cx, cy from the second moments of its pixels 3 sigma
    above the local background, None when too faint (peak under min_snr
    sigma: its shape is noise) or too close to an edge."""
    import numpy as np
    height, width = data.shape
    cx, cy = int(round(float(cx))), int(round(float(cy)))
    R = annulus[1]
    if not (R <= cx < width - R and R <= cy < height - R):
        return None
    cut = data[cy - R:cy + R + 1, cx - R:cx + R + 1].astype("float64")
    gy, gx = np.mgrid[-R:R + 1, -R:R + 1]
    dist = np.hypot(gx, gy)
    ring = cut[(dist >= annulus[0]) & (dist <= annulus[1])]
    background = float(np.median(ring))
    sigma = float(1.4826 * np.median(np.abs(ring - background)))
    values = cut - background
    peak = float(cut[dist <= 3].max())
    if sigma <= 0 or peak - background < min_snr * sigma:
        return None
    w = np.where((dist <= r) & (values > 3 * sigma), values, 0.0)
    total = w.sum()
    # A star covers several pixels: a hot pixel or a cosmic ray left by the
    # dark is one or two (user's DY Peg, Oct 2026: FWHM 0 - 0.9 px in 46
    # images out of 355, the circle shrunk to 3 px)
    if total <= 0 or np.count_nonzero(w) < _MIN_STAR_PIXELS:
        return None
    mx, my = (w * gx).sum() / total, (w * gy).sum() / total
    sxx = (w * (gx - mx) ** 2).sum() / total
    syy = (w * (gy - my) ** 2).sum() / total
    sxy = (w * (gx - mx) * (gy - my)).sum() / total
    half = (sxx + syy) / 2
    root = ((sxx - syy) ** 2 / 4 + sxy ** 2) ** 0.5
    major, minor = half + root, max(half - root, 1e-6)
    fwhm = 2.3548 * ((major + minor) / 2) ** 0.5
    if fwhm < _MIN_STAR_FWHM:
        return None
    return fwhm, float((minor / major) ** 0.5), peak


def star_shape(data, wcs, ra, dec, r=8, annulus=(12, 20), min_snr=10):
    """shape_at() of the star at ra/dec of a plate solved image."""
    x, y = wcs.world_to_pixel_values(ra, dec)
    return shape_at(data, x, y, r=r, annulus=annulus, min_snr=min_snr)


def bright_stars(data, saturation=None, count=40, margin=25, isolation=12):
    """(x, y) of up to `count` bright, unsaturated, isolated stars of the
    image, brightest first: local maxima 15 sigma above the image's
    background, nothing brighter than half of them within `isolation` px."""
    import numpy as np
    sample = data[::4, ::4]
    background = float(np.median(sample))
    sigma = float(1.4826 * np.median(np.abs(sample - background)))
    if sigma <= 0:
        return []
    core = data[1:-1, 1:-1]
    peak = core > background + 15 * sigma
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx or dy:
                peak &= core >= data[1 + dy:data.shape[0] - 1 + dy, 1 + dx:data.shape[1] - 1 + dx]
    ys, xs = np.nonzero(peak)
    ys, xs = ys + 1, xs + 1
    height, width = data.shape
    inside = (xs >= margin) & (xs < width - margin) & (ys >= margin) & (ys < height - margin)
    ys, xs = ys[inside], xs[inside]
    # A star's peak has bright neighbours, a hot pixel none: 3 of its 8 at
    # least 5 sigma above the background
    bright = sum((data[ys + dy, xs + dx] > background + 5 * sigma).astype(int)
                 for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy)
    keep = bright >= 3
    ys, xs = ys[keep], xs[keep]
    values = data[ys, xs]
    if saturation:
        keep = values < saturation
        ys, xs, values = ys[keep], xs[keep], values[keep]
    order = np.argsort(-values)[:count * 5]
    ys, xs, values = ys[order], xs[order], values[order]
    chosen = []
    for i in range(len(xs)):
        near = (np.abs(xs - xs[i]) < isolation) & (np.abs(ys - ys[i]) < isolation)
        near[i] = False
        if (values[near] > 0.5 * values[i]).any():
            continue   # a neighbour in its circle: its shape isn't its own
        chosen.append((int(xs[i]), int(ys[i])))
        if len(chosen) >= count:
            break
    return chosen


# The measuring circle from the stars' size in each image (user-asked Oct
# 2026: one DWARF 3 gives odd-shaped stars - a fixed 5 px radius lost part of
# their light, not the same part from one image to the next)
APERTURE_FWHM = 2.0          # radius = this x the median FWHM of the image,
APERTURE_MIN, APERTURE_MAX = 3.0, 12.0     # within these px
_MIN_SHAPES = 5
# The circle chosen on the light curve itself (user-agreed Oct 2026: DY Peg's
# check star 0.055 at 3 - 4.7 px, 0.070 at 2 x FWHM): each image measured with
# these circles, the one giving the steadiest check star kept
APERTURE_FACTORS = (1.0, 1.25, 1.5, 2.0)


def aperture_circles(fwhm, default=5.0):
    """{factor: radius px} of APERTURE_FACTORS for a FWHM (default for each
    when not sized), and the background annulus beyond the largest - the
    same background whatever the circle."""
    radii = {f: default if fwhm is None else float(min(max(round(f * fwhm, 1), APERTURE_MIN), APERTURE_MAX))
             for f in APERTURE_FACTORS}
    largest = max(radii.values())
    return radii, (int(max(12, largest + 5)), int(max(20, largest + 12)))



def _clipped_std(values):
    """Standard deviation after a 3-sigma clip around the median (a cloud or
    a plane not counted), None under 5 values."""
    import numpy as np
    values = np.asarray(values, dtype=float)
    if values.size < 5:
        return None
    for _ in range(3):
        keep = np.abs(values - np.median(values)) <= 3 * max(float(np.std(values)), 1e-4)
        if keep.all() or keep.sum() < 5:
            break
        values = values[keep]
    return float(np.std(values))


def choose_aperture(frames, comps, fixed, check, excluded=()):
    """(factor, {factor: scatter}) - the circle of APERTURE_FACTORS giving
    the steadiest light curve: the check star's std (its magnitude from the
    other comparison stars' zero point), else the comparison stars' own
    scatter around each image's zero point (median of the images). frames:
    (name, mid, {factor: target}, {comp: {factor: measure}}). A small
    circle loses a part of the star's light that changes with the seeing, a
    large one adds the background's noise - the right one depends on the
    stars and the night. 1.5 x FWHM when it can't be told (fewer than 5
    images). excluded: comparison stars left out of the zero point (a
    variable)."""
    import math
    import numpy as np
    scatters = {}
    for f in APERTURE_FACTORS:
        check_mags, spreads = [], []
        for _, _, _, measured in frames:
            used = {i: m[f] for i, m in measured.items()
                    if (fixed is None or i in fixed) and i != check and i not in excluded}
            if len(used) < 2:
                continue
            zps = np.array([comps[i]["mag"] + 2.5 * math.log10(m[2]) for i, m in used.items()])
            weights = np.array([1.0 / max((1.0857 * m[3] / m[2]) ** 2, 1e-6) for m in used.values()])
            keep = np.abs(zps - np.median(zps)) <= 3 * max(np.std(zps), 1e-3)
            zp = float(np.average(zps[keep], weights=weights[keep]))
            spreads.append(float(np.std(zps[keep])))
            if check is not None and check in measured:
                check_mags.append(-2.5 * math.log10(measured[check][f][2]) + zp)
        value = _clipped_std(check_mags) if check is not None else (
            float(np.median(spreads)) if len(spreads) >= 5 else None)
        if value is not None:
            scatters[f] = value
    if len(scatters) < 2:
        return 1.5, scatters
    return min(scatters, key=scatters.get), scatters

def frame_aperture(data, wcs, stars, saturation=None, default=5.0):
    """(radius, background annulus, median FWHM, median roundness) for one
    image, from the shapes of its bright isolated stars (bright_stars() -
    user's DY Peg, Oct 2026: its few comparison stars sized 1 image out of
    355), its comparison stars when too few are found; the default radius
    when fewer than _MIN_SHAPES could be measured (FWHM None)."""
    import numpy as np
    shapes = []
    for x, y in bright_stars(data, saturation):
        shape = shape_at(data, x, y)
        if shape is not None and not (saturation and shape[2] >= saturation):
            shapes.append(shape)
    if len(shapes) < _MIN_SHAPES:
        for st in stars:
            shape = star_shape(data, wcs, st["ra"], st["dec"])
            if shape is not None and not (saturation and shape[2] >= saturation):
                shapes.append(shape)
    if len(shapes) < _MIN_SHAPES:
        return default, (12, 20), None, None
    fwhm = float(np.median([sh[0] for sh in shapes]))
    roundness = float(np.median([sh[1] for sh in shapes]))
    radius = float(min(max(round(APERTURE_FWHM * fwhm, 1), APERTURE_MIN), APERTURE_MAX))
    annulus = (int(max(12, radius + 5)), int(max(20, radius + 12)))
    return radius, annulus, fwhm, roundness


def simbad_name(name):
    """A star's name without SIMBAD's prefix ("V* DY Peg" -> "DY Peg", "* bet
    Per", "NAME Algol"): findcompstars writes SIMBAD's main identifier, so the
    same star was archived as V_DY_Peg here and DY_Peg there (user's DY Peg
    test, Oct 2026) - its sessions no longer put together."""
    return re.sub(r"^(V\*|\*\*?|NAME)\s+", "", (name or "").strip())


def read_compstars_csv(path):
    """The stars of a findcompstars CSV: list of dict (type, name, ra, dec,
    mag), the target first, its name without SIMBAD's prefix (simbad_name)."""
    stars = []
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(line for line in f if line.strip() and not line.startswith("#")):
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            try:
                stars.append({"type": row.get("type", ""), "name": simbad_name(row.get("name", "")),
                              "ra": float(row["ra"]), "dec": float(row["dec"]),
                              "mag": float(row["mag"]) if row.get("mag") else None})
            except (KeyError, ValueError):
                continue
    return sorted(stars, key=lambda st: st["type"].lower() != "target")


def _airmass(coord, when, observer):
    """The star's airmass at `when` from `observer` (Pickering 2002, good
    down to the horizon); None without a site, or below the horizon."""
    if observer is None:
        return None
    try:
        import math
        import warnings
        from astropy.coordinates import AltAz
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")   # UT1 from the bundled IERS values: arcseconds
            alt = float(coord.transform_to(AltAz(obstime=when, location=observer)).alt.deg)
    except Exception:
        return None
    if alt <= 0:
        return None
    return 1.0 / math.sin(math.radians(alt + 244.0 / (165.0 + 47.0 * alt ** 1.1)))


def _read_frame(path, utc_offset_h, with_data=True):
    """(data float32 | None, wcs, mid-exposure Time UTC, header) of an image."""
    import warnings
    from astropy.io import fits as _fits
    from astropy.wcs import WCS
    from astropy.time import Time
    import astropy.units as u
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with _fits.open(path) as hdul:
            header = hdul[0].header
            data = hdul[0].data.astype("float32") if with_data else None   # half the memory of float64
            wcs = WCS(header)
    if data is not None:
        if data.ndim == 3:
            data = data[0]
        if data.max() <= 1.5:   # 32-bit float image: 0..1
            data = data * 65535.0
    start = (Time(str(header["DATE-OBS"]).replace("Z", ""), format="isot", scale="utc")
             - (utc_offset_h or 0.0) * u.hour)
    mid = start + float(header.get("EXPTIME", 0) or 0) / 2 * u.s
    return data, wcs, mid, header


def blended_comparisons(files, target, comps, aperture_r):
    """The comparison stars (indexes) with another catalogue star or the
    target within twice the aperture, in the first plate solved image."""
    import numpy as np
    for path in files:
        try:
            _, wcs, _, _ = _read_frame(path, 0, with_data=False)
        except Exception:
            continue
        if not wcs.has_celestial:
            continue
        xy = np.array([wcs.world_to_pixel_values(st["ra"], st["dec"]) for st in [target] + comps], dtype=float)
        blended = set()
        for i in range(len(comps)):
            others = np.delete(xy, i + 1, axis=0)
            if (np.hypot(*(others - xy[i + 1]).T) < 2 * aperture_r).any():
                blended.add(i)
        return blended
    return set()


def measure_frame(path, target, comps, blended, saturation, keep_saturated, aperture_r, utc_offset_h,
                  fallback_fwhm=None, final=True):
    """One image of differential_light_curve(): {"skip": why | None, "mid":
    (jd1, jd2), "instrument", "sized", "fwhm", "roundness", "radii",
    "position", "t", "measured"} - picklable, so that images can be measured
    in other processes. final False: an image whose stars couldn't be sized
    returns {"need_fwhm": True} - its circles are the previous image's,
    known once they are measured in order."""
    try:
        data, wcs, mid, header = _read_frame(path, utc_offset_h)
        if not wcs.has_celestial:
            return {"skip": "no plate solve"}
        instrument = {key: str(header.get(key, "")).strip()
                      for key in ("TELESCOP", "CAMERA", "FILTER", "EXPTIME", "GAIN")}
    except Exception as e:
        return {"skip": str(e)}
    out = {"skip": None, "mid": (float(mid.jd1), float(mid.jd2)), "instrument": instrument}
    try:
        import numpy as np
        out["bkg"] = float(np.median(data))   # the image's background (the failed frames' gate)
    except Exception:
        pass
    try:
        import numpy as np
        from astropy.wcs.utils import proj_plane_pixel_scales
        out["scale"] = float(np.mean(proj_plane_pixel_scales(wcs)))
    except Exception:
        pass
    # The same circles for every star of the image, sized on its stars
    _, _, fwhm, roundness = frame_aperture(
        data, wcs, [st for i, st in enumerate(comps) if i not in blended], saturation, aperture_r)
    if fwhm is None and not final:
        return {"need_fwhm": True}
    radii, annulus = aperture_circles(fwhm if fwhm is not None else fallback_fwhm, aperture_r)
    out.update(sized=True, fwhm=fwhm, roundness=roundness, radii=radii,
               position=tuple(float(v) for v in wcs.world_to_pixel_values(target["ra"], target["dec"])))
    t = _star_measure(data, wcs, target["ra"], target["dec"], annulus=annulus, radii=set(radii.values()))
    if t is not None:
        t = {f: t[r] for f, r in radii.items()}
    if t is None or min(m[2] for m in t.values()) <= 0:
        out["skip"] = "target not measured"
        return out
    peak = next(iter(t.values()))[0]
    if saturation and peak >= saturation and not keep_saturated:
        out["skip"] = f"target saturated (peak {peak:.0f})"
        return out
    # keep_saturated (user-asked Oct 2026: DY Peg at gain 110, saturated at its
    # maximum, compared with another software's curve that kept it): measured,
    # flagged - the comparison stars still left out above the level
    measured = {}
    for i, st in enumerate(comps):
        if i in blended:
            continue
        m = _star_measure(data, wcs, st["ra"], st["dec"], annulus=annulus, radii=set(radii.values()))
        if m is None:
            continue
        m = {f: m[r] for f, r in radii.items()}
        if min(v[2] for v in m.values()) > 0 and not (saturation and next(iter(m.values()))[0] >= saturation):
            measured[i] = m
    out.update(t=t, measured=measured)
    return out


def differential_light_curve(files, stars, out_csv, aperture_r=5, saturation=None, utc_offset_h=0.0, progress=None,
                             site=None, session_name="", keep_saturated=False, elements=None, chart="",
                             measure_many=None):
    """Differential photometry of the target over plate solved images (user-
    requested Oct 2026, instead of Siril's light_curve: in 1.4.0 - 1.4.2 its
    -autoring loses the reference's plate solve, its default min_val rejects
    dark-subtracted stars, a setphot without -dyn_ratio fixes its aperture,
    and its reference frame must match the others' orientation - one real
    test after another). Each image measured with its own plate solve, so no
    registration: the target and comparison stars at their coordinates
    (_star_measure), a zero point per image from the comparison stars
    (catalogue V - instrumental magnitude, weighted mean after a 3-sigma
    clip; the same comparison stars in every image when enough of them are
    measured in 90 % of the images), the target's magnitude and its error.
    Time: the middle of the
    exposure (DATE-OBS is its start once fix_dwarf_date_obs() ran), as JD
    UTC, HJD UTC and BJD TDB. utc_offset_h: DATE-OBS's UTC offset - the DWARF
    writes its local time there (user-checked Oct 2026: the last frame of a
    session at 04:10 by DATE-OBS, the next session started at 04:22 French
    summer time on the same DWARF 3). Writes out_csv; returns the summary
    lines. progress(done, total): called after each image (user-reported
    Oct 2026: Siril stopped on a 141-image session, nothing in its log while
    the measurement ran).
    site: (latitude, longitude[, name]) of the observation (the DWARF's FITS
    has none: the session's location in the archive) - each point's airmass;
    session_name, the instrument (first image's header) and the site in the
    CSV's header lines (user-requested Oct 2026: several sessions of a star
    put together later).
    Images hit by a cloud (flag_cloudy()) kept in the CSV, flagged (cloudy),
    out of the means and the fit. elements: the star's {"period", "epoch",
    "type", "source"} (VSX) - the time of each maximum / minimum inside the
    session, and its O-C (find_extrema(), user-requested Oct 2026, issue
    #200), in the summary, the plot and extrema_<sequence>.csv."""
    import math
    import numpy as np
    from astropy.time import Time
    from astropy.coordinates import SkyCoord, EarthLocation
    import astropy.units as u
    from astropy.utils import iers
    # No IERS download, and its bundled values accepted however old (user-
    # reported Oct 2026: "interpolating from IERS_Auto using predictive values
    # that are more than 30.0 days old" stopped the photometry). The times are
    # computed at the geocentre: the Earth's rotation (UT1) plays no part,
    # the light time and UTC -> TDB don't need these tables.
    iers.conf.auto_download = False
    iers.conf.auto_max_age = None
    iers.conf.iers_degraded_accuracy = "ignore"

    target, comps = stars[0], [st for st in stars[1:] if st["mag"] is not None]
    coord = SkyCoord(target["ra"] * u.deg, target["dec"] * u.deg)
    geocentre = EarthLocation.from_geocentric(0, 0, 0, unit=u.m)
    observer = None
    if site and site[0] is not None and site[1] is not None:
        observer = EarthLocation(lat=float(site[0]) * u.deg, lon=float(site[1]) * u.deg, height=0 * u.m)
    instrument = {}
    rows, skipped, frames, frame_info = [], [], [], []
    # Comparison stars with another catalogue star (or the target) within
    # twice the aperture, from the first plate solved image - both in its
    # aperture, it is measured too bright (user's HD 216964 test, Oct 2026:
    # comparisons 1 and 2, V 12.20, 4 px apart, each measured 0.7 mag brighter)
    blended = blended_comparisons(files, target, comps, aperture_r)
    if blended:
        skipped.append(f"comparison star(s) {', '.join(comps[i]['name'] for i in sorted(blended))}: "
                       f"another star within {2 * aperture_r} px, left out")
    # The target's place in each image (user's two DWARF 3 at once, Oct 2026: 0.04 mag
    # apart on one of them only - a dust shadow, no flat?): x, y in the CSV
    # The frames the DWARF rejected (photometry_script's failed_frames.json,
    # in the working directory above process/): their mid-exposure times
    failed_jds = []
    if files:
        sidecar = os.path.join(os.path.dirname(os.path.dirname(files[0])), FAILED_FRAMES_FILE)
        if os.path.isfile(sidecar):
            try:
                with open(sidecar, encoding="utf-8") as fh:
                    failed_jds = [float(v) for v in json.load(fh)]
            except Exception:
                failed_jds = []
    bkgs = {}        # image -> background (ADU)
    positions = {}
    shapes = {}      # image -> (median FWHM px, roundness, {factor: the circle's radius})
    last_fwhm = None
    pixel_scale = None   # degrees per pixel, of the last image measured
    args = (target, comps, blended, saturation, keep_saturated, aperture_r, utc_offset_h)
    # Each image measured alone (measure_frame()): by measure_many when given
    # (Scope Archive: in parallel, other processes - user-asked Nov 2026, 1 min
    # 15 s there for 23 s in Siril), else here one after the other. An image
    # whose stars couldn't be sized takes the circles of the image before it,
    # as before: measured again here, in order, once that one is known
    if measure_many is not None:
        results = measure_many(files, args, progress)
    else:
        results = None
    for index, path in enumerate(files, 1):
        if results is None:
            if progress is not None:
                progress(index - 1, len(files))
            r = measure_frame(path, *args, fallback_fwhm=last_fwhm, final=True)
        else:
            r = results[index - 1]
            if r.get("need_fwhm"):
                r = measure_frame(path, *args, fallback_fwhm=last_fwhm, final=True)
        name = os.path.basename(path)
        if r.get("bkg") is not None:
            bkgs[name] = r["bkg"]
        if r.get("instrument") and not instrument:
            instrument = r["instrument"]
        if r.get("scale"):
            pixel_scale = r["scale"]
        if r.get("sized"):
            if r["fwhm"] is not None:
                last_fwhm = r["fwhm"]
            shapes[name] = (r["fwhm"], r["roundness"], r["radii"])
            positions[name] = r["position"]
        if r.get("skip"):
            skipped.append(f"{name}: {r['skip']}")
            continue
        mid = Time(r["mid"][0], r["mid"][1], format="jd", scale="utc")
        frames.append((name, mid, r["t"], r["measured"]))
    if progress is not None:
        progress(len(files), len(files))

    # Failed frames only (the DWARF rejected them: twilight, a light, the
    # moon, a cloud): left out when their background is above 2 x the
    # median of the others' (the frames it kept are not gated here)
    if failed_jds and frames:
        is_failed = {name: _is_failed_frame_mid(mid.jd, failed_jds) for name, mid, _, _ in frames}
        kept_bkg = [bkgs[n] for n in is_failed if not is_failed[n] and n in bkgs]
        ref_bkg = float(np.median(kept_bkg)) if kept_bkg else None
        if ref_bkg and ref_bkg > 0:
            high = [n for n in is_failed if is_failed[n] and bkgs.get(n, 0) > 2.0 * ref_bkg]
            for n in high:
                skipped.append(f"{n}: failed frame, background {bkgs[n]:.0f} ADU above 2 x the others' "
                               f"median ({ref_bkg:.0f}), left out")
            if high:
                frames = [fr for fr in frames if fr[0] not in high]

    # The same comparison stars in every image (user-reported Oct 2026: 19 to
    # 23 of them from one image to the next made the zero point jump): those
    # measured in at least 90 % of the images, else each image's own
    counts = [sum(1 for _, _, _, measured in frames if i in measured) for i in range(len(comps))]
    fixed = {i for i, n in enumerate(counts) if frames and n >= 0.9 * len(frames)}
    if len(fixed) < 3:
        fixed = None
    # Check star (as HD 218587 in V. Lecomte's DY Peg procedure, Oct 2026):
    # the comparison star closest to the target's magnitude among the most
    # measured ones, measured like the target and left out of the zero point -
    # flat, it shows the target's changes are real
    target_mag = target.get("mag")
    candidates = [i for i in (fixed or range(len(comps))) if counts[i] >= 0.9 * max(counts or [0]) and counts[i]]
    check = None
    if len(candidates) >= 4:
        check = min(candidates, key=lambda i: abs(comps[i]["mag"] - (target_mag if target_mag is not None else comps[i]["mag"])))
    def _at(frames_all, f):
        return [(name, mid, t[f], {i: m[f] for i, m in measured.items()}) for name, mid, t, measured in frames_all]

    def _zero_points(frames, excluded):
        """The rows and frame_info (field_variability()) of the frames, the
        comparison stars in `excluded` left out of the zero point; with the
        lines to add to `skipped`."""
        rows, frame_info, notes = [], [], []
        for name, mid, t, measured in frames:
            used = {i: m for i, m in measured.items() if (fixed is None or i in fixed) and i != check
                    and i not in excluded}
            if len(used) < 2:
                notes.append(f"{name}: fewer than 2 comparison stars measured")
                continue
            ids = list(used)
            zps = np.array([comps[i]["mag"] + 2.5 * math.log10(m[2]) for i, m in used.items()])
            weights = np.array([1.0 / max((1.0857 * m[3] / m[2]) ** 2, 1e-6) for m in used.values()])
            keep = np.abs(zps - np.median(zps)) <= 3 * max(np.std(zps), 1e-3)
            zps, weights = zps[keep], weights[keep]
            zp = float(np.average(zps, weights=weights))
            # Field survey: the zero point's terms kept, for each star's own
            # magnitude from the others (field_variability())
            zp_terms = {i: (z, w) for i, z, w in zip([i for i, k in zip(ids, keep) if k], zps, weights)}
            frame_info.append((mid, measured, zp_terms, float(weights.sum()), float((zps * weights).sum())))
            zp_err = float(np.std(zps) / math.sqrt(len(zps)))
            mag = -2.5 * math.log10(t[2]) + zp
            err = math.hypot(1.0857 * t[3] / t[2], zp_err)
            check_mag = check_err = None
            if check is not None and check in measured:
                cm = measured[check]
                check_mag = -2.5 * math.log10(cm[2]) + zp
                check_err = math.hypot(1.0857 * cm[3] / cm[2], zp_err)
            try:
                hjd = (mid + mid.light_travel_time(coord, "heliocentric", location=geocentre)).utc.jd
                bjd = (mid.tdb + mid.light_travel_time(coord, "barycentric", location=geocentre)).jd
            except Exception as e:   # astropy's time tables: the magnitudes are kept
                hjd = bjd = None
                if not any(line.startswith("HJD / BJD not computed") for line in notes):
                    notes.append(f"HJD / BJD not computed: {str(e).splitlines()[0]}")
            rows.append((name, mid.utc.jd, hjd, bjd, mag, err, len(zps), t[0], check_mag, check_err,
                         _airmass(coord, mid, observer), positions.get(name),
                         bool(saturation and t[0] >= saturation)))
        return rows, frame_info, notes

    # A variable among the comparison stars (user's DY Peg, Oct 2026: its star
    # 24 at 2.6 x the scatter of similar stars, measured 0.4 mag off its
    # catalogue V - a V 10.5 star of B-V 1.9 30" away in Stellarium, not in
    # findcompstars' list): found on a first pass (1.5 x FWHM), out of the
    # zero point from then on - the circle's choice included. Still in the
    # field survey.
    _, first_info, _ = _zero_points(_at(frames, 1.5), set())
    zp_stars = {i for _, _, zp_terms, _, _ in first_info for i in zp_terms}
    first_stats = _variability_stats(first_info) or []
    variables = {st["i"] for st in first_stats
                 if st["ratio"] >= ZP_VARIABLE_RATIO and st["chi2"] >= ZP_VARIABLE_CHI2} & zp_stars
    if len(zp_stars - variables) < 3:
        variables = set()
    # The circle: the one giving the steadiest check star (choose_aperture())
    factor, scatters = choose_aperture(frames, comps, fixed, check, variables)
    frames = _at(frames, factor)
    shapes = {name: (fwhm, roundness, radii[factor]) for name, (fwhm, roundness, radii) in shapes.items()}
    rows, frame_info, notes = _zero_points(frames, variables)
    skipped += notes
    rows.sort(key=lambda r: r[1])
    # A cloud (or a plane): fewer comparison stars, larger errors - flagged
    # among the unsaturated images (the saturated ones are apart already)
    unsat = [i for i, r in enumerate(rows) if not r[12]]
    cloudy = set()
    if unsat:
        flags = flag_cloudy([rows[i][6] for i in unsat], [rows[i][5] for i in unsat])
        cloudy = {i for i, flag in zip(unsat, flags) if flag}
    rows = [r + (i in cloudy,) for i, r in enumerate(rows)]
    mid_of = {name: mid.jd for name, mid, _, _ in frames}
    failed_names = {name for name, jd in mid_of.items() if failed_jds and _is_failed_frame_mid(jd, failed_jds)}

    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([f"# {target['name']}: differential photometry, green channel (TG), "
                         f"{len(comps)} comparison stars ({f'AAVSO sequence, chart {chart}' if chart else 'findcompstars'}), "
                         "times at mid-exposure in UTC "
                         f"(DATE-OBS taken as UTC{utc_offset_h:+g} h)"])
        # One "# key: value" line each, for the sessions put together later
        meta = [("session", session_name),
                ("instrument", " ".join(v for v in (instrument.get("TELESCOP"), instrument.get("CAMERA")) if v)),
                ("filter", instrument.get("FILTER", "")),
                ("exposure_s", instrument.get("EXPTIME", "")), ("gain", instrument.get("GAIN", "")),
                ("site", "" if observer is None else
                 f"{float(site[0]):.5f} {float(site[1]):.5f}" + (f" {site[2]}" if len(site) > 2 and site[2] else "")),
                ("target", f"{target['name']} {target['ra']:.6f} {target['dec']:.6f}"),
                ("check_star", "" if check is None else
                 f"{comps[check]['name']} {comps[check]['ra']:.6f} {comps[check]['dec']:.6f} V {comps[check]['mag']}"),
                # The AAVSO sequence's chart (aavso_sequence()): the session can be sent to the AAVSO
                ("aavso_chart", chart or ""),
                ("filter_band", "TG")]
        for key, value in meta:
            if value:
                writer.writerow([f"# {key}: {value}"])
        check_label = f"check_{comps[check]['name']}" if check is not None else "check"
        writer.writerow(["file", "JD_UTC", "HJD_UTC", "BJD_TDB", "mag", "err", "n_comp", "peak",
                         f"{check_label}_mag", f"{check_label}_err", "airmass", "x", "y", "target_saturated",
                         "cloudy", "fwhm_px", "roundness", "aperture_px", "failed_frame"])
        for name, jd, hjd, bjd, mag, err, n, peak, cmag, cerr, airmass, xy, sat, cloud in rows:
            fwhm, roundness, radius = shapes.get(name, (None, None, None))
            writer.writerow([name, f"{jd:.6f}", "" if hjd is None else f"{hjd:.6f}", "" if bjd is None else f"{bjd:.6f}",
                             f"{mag:.4f}", f"{err:.4f}", n, f"{peak:.0f}",
                             "" if cmag is None else f"{cmag:.4f}", "" if cerr is None else f"{cerr:.4f}",
                             "" if airmass is None else f"{airmass:.3f}",
                             "" if xy is None else f"{xy[0]:.1f}", "" if xy is None else f"{xy[1]:.1f}",
                             "yes" if sat else "", "yes" if cloud else "",
                             "" if fwhm is None else f"{fwhm:.2f}", "" if roundness is None else f"{roundness:.2f}",
                             "" if radius is None else f"{radius:.1f}",
                             "yes" if name in failed_names else ""])

    summary = [f"Light curve of {target['name']}: {len(rows)} of {len(files)} images measured -> {out_csv}",
               f"  DATE-OBS taken as UTC{utc_offset_h:+g} h (the DWARF's local time)"]
    if failed_names:
        n_failed_kept = sum(1 for r in rows if r[0] in failed_names)
        summary.append(f"  {n_failed_kept} of the {len(failed_names)} measured frames the DWARF rejected "
                       f"are in the curve (failed_frame = yes in the CSV)")
    sized = [v for v in shapes.values() if v[0] is not None]
    if sized:
        f_med = float(np.median([v[0] for v in sized]))
        scale = ""
        if pixel_scale:
            scale = f" = {f_med * pixel_scale * 3600:.1f}\""
        radii = [v[2] for v in sized]
        summary.append(f"  stars: FWHM {f_med:.2f} px{scale} (median; {min(v[0] for v in sized):.2f} - "
                       f"{max(v[0] for v in sized):.2f}), roundness {float(np.median([v[1] for v in sized])):.2f} "
                       f"(1 = round), sized in {len(sized)} of {len(shapes)} images; measuring circle "
                       f"{min(radii):g} - {max(radii):g} px ({factor:g} x FWHM)")
        if scatters:
            what = "check star std" if check is not None else "comparison stars' scatter"
            summary.append(f"  circle chosen on the {what}: " + ", ".join(
                f"{f:g} x FWHM {v:.3f}" + (" <-" if f == factor else "") for f, v in sorted(scatters.items())))
    elif shapes:
        summary.append(f"  stars: not sized (too few bright isolated stars) - measuring circle {aperture_r:g} px")
    if rows:
        unsaturated = [r for r in rows if not r[12] and not r[13]] or rows
        mags = np.array([r[4] for r in unsaturated])
        summary.append(f"  mag {mags.mean():.3f} (std {mags.std():.3f}, median error {np.median([r[5] for r in rows]):.3f}), "
                       f"{int(np.median([r[6] for r in rows]))} comparison stars per image"
                       + (f" (the same {len(fixed)} in every image)" if fixed else ""))
    if variables:
        ratios = {st["i"]: st["ratio"] for st in first_stats}
        summary.append("  left out of the zero point, variable: " + ", ".join(
            f"comparison {comps[i]['name']} (V {comps[i]['mag']}, {ratios.get(i, 0):.1f} x the scatter of similar stars)"
            for i in sorted(variables)))
    if rows and check is not None:
        cmags = np.array([r[8] for r in rows if r[8] is not None and not r[13]])
        if cmags.size:
            summary.append(f"  check star (comparison {comps[check]['name']}, V {comps[check]['mag']:.2f}): "
                           f"std {cmags.std():.3f}")
    try:
        summary += field_variability(comps, frame_info, os.path.dirname(out_csv) or ".", target)
    except Exception as e:
        summary.append(f"  field survey not done: {e}")
    if cloudy:
        summary.append(f"  {len(cloudy)} image(s) left out of the means: clouds (fewer comparison stars, larger "
                       "errors) - kept in the CSV, flagged (cloudy)")
    extrema, curve = [], None
    if rows:
        extrema, curve, lines = _session_extrema(rows, target["name"], elements, out_csv, utc_offset_h)
        summary += lines
    if rows:
        png = os.path.splitext(out_csv)[0] + ".png"
        try:
            plot_light_curve(rows, png, target["name"],
                             f"check: comparison {comps[check]['name']} (V {comps[check]['mag']:.2f})" if check is not None else None,
                             target_v=target.get("mag"), check_v=comps[check]["mag"] if check is not None else None,
                             extrema=extrema, curve=curve)
            summary.append(f"  plot -> {png}")
        except Exception as e:
            summary.append(f"  plot not drawn: {e}")
    saturated = sum(1 for line in skipped if ": target saturated" in line) + sum(1 for r in rows if r[12])
    if keep_saturated and any(r[12] for r in rows):
        summary.append(f"  {sum(1 for r in rows if r[12])} saturated image(s) kept on request, flagged "
                       "(target_saturated): measured too faint, out of the mean")
    if files and saturated >= 0.3 * len(files):
        summary.append(f"  WARNING: the target saturated in {saturated} of {len(files)} images - its brightest phases "
                       + ("measured too faint (kept, flagged)" if keep_saturated else "left out")
                       + ": a lower gain or a shorter exposure next time (Check exposure)")
    summary += _skipped_summary(skipped)
    return summary


def _session_extrema(rows, star, elements, out_csv, utc_offset_h):
    """(extrema, fitted curve, summary lines) of a light curve's rows - see
    find_extrema(); extrema_<sequence>.csv next to out_csv when found."""
    import numpy as np
    elements = elements or {}
    kind = extremum_kind(elements.get("type"))
    period, epoch = elements.get("period"), elements.get("epoch")
    kept = [r for r in rows if not r[12] and not r[13]]
    if not kept:
        return [], None, []
    times = [r[2] if r[2] is not None else r[1] for r in kept]
    hjd_to_jd = float(np.median([r[2] - r[1] for r in kept if r[2] is not None] or [0.0]))
    hjd_to_bjd = float(np.median([r[3] - r[2] for r in kept if r[2] is not None and r[3] is not None] or [0.0]))
    source = elements.get("source") or ""
    try:
        extrema, curve = find_extrema(times, [r[4] for r in kept], [r[5] for r in kept], kind, period, epoch)
    except Exception as e:
        return [], None, [f"  time of {'maximum' if kind == 'max' else 'minimum'} not computed: {e}"]
    lines = extremum_header(kind, period, epoch, source, elements.get("error"))
    lines += extrema_summary(extrema, kind, star, period, source, hjd_to_jd, hjd_to_bjd, utc_offset_h, len(kept))
    if not extrema and any(r[12] for r in rows):
        lines.append("    the saturated images are left out: the brightest phases are missing (Check exposure)")
    path = os.path.join(os.path.dirname(out_csv) or ".",
                        "extrema_" + os.path.basename(out_csv)[len("light_curve_"):])
    if not extrema and os.path.isfile(path):   # an earlier run's
        try:
            os.remove(path)
        except OSError:
            pass
    if extrema:
        try:
            write_extrema_csv(path, extrema, kind, star, period, epoch, source, hjd_to_jd, hjd_to_bjd, utc_offset_h)
            lines.append(f"    -> {path}")
        except OSError as e:
            lines.append(f"    {os.path.basename(path)} not written: {e}")
    return extrema, curve, lines


def extremum_header(kind, period, epoch, source, error=None):
    word = "maxima" if kind == "max" else "minima"
    if period:
        return [f"  times of {word}: P {period} d" + (f", epoch HJD {epoch}" if epoch else ", no epoch: no O-C")
                + (f" ({source})" if source else "")]
    return [f"  times of {word}: no period known" + (f" ({error})" if error else "")
            + " - the session's own extremum only"]


def _skipped_summary(skipped, examples=3):
    """The images left out, by reason: one line each with a few examples
    (user's 509-image DY Peg run, Oct 2026: 425 "target saturated" lines
    buried the summary) - a saturated target's peaks as their range."""
    import re as _re
    lines, groups = [], {}
    for line in skipped:
        if line.startswith("HJD") or ": " not in line:
            lines.append(f"  {line}")
            continue
        if line.startswith("comparison star"):   # not an image
            lines.append(f"  skipped {line}")
            continue
        name, reason = line.split(": ", 1)
        peak = _re.match(r"target saturated \(peak (\d+)\)", reason)
        key = "target saturated" if peak else reason
        group = groups.setdefault(key, {"names": [], "peaks": []})
        group["names"].append(name)
        if peak:
            group["peaks"].append(int(peak.group(1)))
    for reason, group in groups.items():
        names = group["names"]
        text = f"  skipped {len(names)} image(s): {reason}"
        if group["peaks"]:
            text += f" (peak {min(group['peaks'])} - {max(group['peaks'])})"
        text += " - " + ", ".join(names[:examples]) + (f"... (+{len(names) - examples})" if len(names) > examples else "")
        lines.append(text)
    return lines


# A comparison star left out of the zero point: a scatter 1.5 x that of
# similar stars and 5 x its own errors - looser than the survey's candidate
# (2 x, chi2 2): user's DY Peg, Oct 2026, its star 24 (30" from a V 10.5 red
# star) at 2.6 x / chi2 56 one night, 1.9 x / chi2 27 the next - the second
# night kept in the zero point. No other star of the zero point beyond both.
ZP_VARIABLE_RATIO = 1.5
ZP_VARIABLE_CHI2 = 5.0


def _variability_stats(frame_info, min_frames=10, flag_ratio=2.0, flag_chi2=2.0):
    """Each comparison star's scatter from the zero point of the others
    (field_variability()): [{"i", "n", "mag", "std", "err", "chi2", "ratio",
    "candidate"}] by ratio, None under 5 stars measured enough."""
    import math
    import numpy as np
    series = {}
    for mid, measured, zp_terms, w_sum, wz_sum in frame_info:
        for i, m in measured.items():
            if m[2] <= 0:
                continue
            if i in zp_terms:   # the star itself left out of its zero point
                z_i, w_i = zp_terms[i]
                if w_sum - w_i <= 0:
                    continue
                zp = (wz_sum - z_i * w_i) / (w_sum - w_i)
            else:
                zp = wz_sum / w_sum
            series.setdefault(i, []).append((-2.5 * math.log10(m[2]) + zp, 1.0857 * m[3] / m[2]))
    stats = []
    for i, values in series.items():
        if len(values) < min_frames:
            continue
        mags = np.array([v[0] for v in values])
        errs = np.array([v[1] for v in values])
        stats.append({"i": i, "n": len(mags), "mag": float(np.median(mags)), "std": float(np.std(mags)),
                      "err": float(np.median(errs)),
                      "chi2": float(np.mean(((mags - mags.mean()) / np.maximum(errs, 1e-4)) ** 2))})
    if len(stats) < 5:
        return None
    for st in stats:   # the scatter expected at its brightness: the others'
        similar = [o["std"] for o in stats if o is not st and abs(o["mag"] - st["mag"]) <= 0.5]
        if len(similar) < 3:
            similar = sorted((o for o in stats if o is not st), key=lambda o: abs(o["mag"] - st["mag"]))[:5]
            similar = [o["std"] for o in similar]
        st["ratio"] = st["std"] / max(float(np.median(similar)), 1e-4)
    stats.sort(key=lambda st: st["ratio"], reverse=True)
    for st in stats:
        st["candidate"] = st["ratio"] >= flag_ratio and st["chi2"] >= flag_chi2

    return stats


def field_variability(comps, frame_info, folder, target, min_frames=10, flag_ratio=2.0, flag_chi2=2.0):
    """Variability survey of the field (user-requested Oct 2026: the stars
    found in a session measured too): each comparison star's magnitude in
    each image from the zero point of the others (leave-one-out), then its
    scatter against that of the stars of similar brightness (median within
    0.5 mag): a ratio of flag_ratio or more, and a scatter flag_chi2 times
    its own errors (chi2) - a faint star's noise alone isn't one -, makes it a
    candidate variable.
    Known variables are not in findcompstars' list, the candidates are
    uncatalogued ones (or a bad comparison star). Writes stars_variability.csv
    and .png in folder; returns the summary lines."""
    stats = _variability_stats(frame_info, min_frames, flag_ratio, flag_chi2)
    if stats is None:
        return ["  field survey: fewer than 5 stars measured in enough images"]

    out_csv = os.path.join(folder, "stars_variability.csv")
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([f"# Field of {target['name']}: comparison stars, each from the zero point of the others; "
                         f"ratio = its scatter / the median scatter of stars within 0.5 mag"])
        writer.writerow(["name", "ra", "dec", "V_catalogue", "n", "mag", "std", "median_err", "chi2", "ratio", "candidate"])
        for st in stats:
            c = comps[st["i"]]
            writer.writerow([c["name"], f"{c['ra']:.6f}", f"{c['dec']:.6f}", c["mag"], st["n"], f"{st['mag']:.4f}",
                             f"{st['std']:.4f}", f"{st['err']:.4f}", f"{st['chi2']:.2f}", f"{st['ratio']:.2f}",
                             "yes" if st["candidate"] else ""])
    candidates = [st for st in stats if st["candidate"]]
    lines = [f"Field survey: {len(stats)} stars -> {out_csv}",
             f"  {len(candidates)} candidate variable(s) (scatter {flag_ratio:g} x that of similar stars, chi2 >= {flag_chi2:g})"]
    for st in candidates[:5]:
        c = comps[st["i"]]
        lines.append(f"    star {c['name']}: RA {c['ra']:.5f} Dec {c['dec']:+.5f}, V {c['mag']}, "
                     f"std {st['std']:.3f} ({st['ratio']:.1f} x, chi2 {st['chi2']:.1f})")

    png = os.path.join(folder, "stars_variability.png")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(9, 5.5), dpi=110)
        mags = [st["mag"] for st in stats]
        ax.scatter(mags, [st["std"] for st in stats], s=18, color="#1f5fbf", label="comparison stars")
        ax.scatter([st["mag"] for st in candidates], [st["std"] for st in candidates], s=40, facecolors="none",
                   edgecolors="#c03030", linewidths=1.5, label=f"candidates ({flag_ratio:g} x the scatter)")
        for st in candidates[:10]:
            ax.annotate(comps[st["i"]]["name"], (st["mag"], st["std"]), textcoords="offset points", xytext=(4, 4),
                        fontsize=8, color="#c03030")
        ax.scatter([st["mag"] for st in stats], [st["err"] for st in stats], s=8, color="#999999", marker="_",
                   label="median error")
        ax.set_xlabel("Magnitude (TG)")
        ax.set_ylabel("Scatter over the session (mag)")
        ax.set_title(f"Field of {target['name']} - scatter against magnitude")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=9)
        fig.tight_layout()
        fig.savefig(png)
        plt.close(fig)
        lines.append(f"  plot -> {png}")
    except Exception as e:
        lines.append(f"  survey plot not drawn: {e}")
    return lines


# Where the photometry's results are archived with the session (user-requested
# Oct 2026: shown in Dwarfium Scope Archive's Explore, kept with the archive):
# _PHOTOMETRY/<star>/<session folder>/ at the root of the archive (by star,
# user-requested Oct 2026: a star's sessions side by side, to put together) -
# the backup's
# Astronomy folder, the level of RESTACKED, given by Scope Archive in
# siril_session.json ("astronomy_root") - the same convention as its
# api/photometry_results.py and api/archive_paths.py
PHOTOMETRY_DIR = "_PHOTOMETRY"   # api/archive_paths.py's


# Comparison stars when Siril's findcompstars can't reach its catalog server
# (user-reported Oct 2026: VizieR at Strasbourg down two days running): APASS
# from VizieR's mirrors, then the AAVSO's own comparison stars (VSP), then an
# earlier run's list (archived_compstars())
_VIZIER_MIRRORS = ("vizier.cfa.harvard.edu", "vizier.nao.ac.jp", "vizier.iucaa.in")
_VSP_URL = "https://app.aavso.org/vsp/api/chart/"
_COMP_RADIUS_DEG = 0.6       # a DWARF's field (the stars outside the images are not measured)
_COMP_DV = 3.0               # as Siril's findcompstars: within 3 mag of the target,
_COMP_MAX_ERR = 0.03         # a V error of 0.03 at most


def _http_text(url, params, timeout=20):
    """The answer's text: requests when Siril's Python has it, else urllib
    (as _vsx_object()). Raises on a network / HTTP error."""
    try:
        import requests
    except ImportError:
        requests = None
    if requests is not None:
        response = requests.get(url, params=params, headers={"User-Agent": _VSX_HEADERS["User-Agent"]},
                                timeout=timeout)
        response.raise_for_status()
        return response.text
    import ssl
    import urllib.parse
    import urllib.request
    try:
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        context = ssl.create_default_context()
    request = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
                                     headers={"User-Agent": _VSX_HEADERS["User-Agent"]})
    with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
        return response.read().decode("utf-8", "replace")


def _sexagesimal(text, hours):
    parts = [float(p) for p in re.split(r"[:\s]+", str(text).strip().lstrip("+-")) if p]
    value = parts[0] + (parts[1] if len(parts) > 1 else 0) / 60 + (parts[2] if len(parts) > 2 else 0) / 3600
    value = -value if str(text).strip().startswith("-") else value
    return value * 15 if hours else value


def parse_vizier_tsv(text):
    """Rows of a VizieR ASU-TSV answer as dicts (its column names): the
    lines after the header's "---" line, "#" comments left out."""
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    for i, line in enumerate(lines):
        if line.startswith("-"):
            header = [h.strip() for h in lines[i - 2].split("\t")] if i >= 2 else []
            return [dict(zip(header, (v.strip() for v in row.split("\t")))) for row in lines[i + 1:]]
    return []


def apass_from_mirrors(ra, dec, v_target, errors=None):
    """[(ra, dec, V)] of APASS DR9 (VizieR II/336) around ra/dec from the
    first VizieR mirror answering - within _COMP_DV of the target's V,
    e_V <= _COMP_MAX_ERR - and the mirror's name; ([], None) when none."""
    params = {"-source": "II/336/apass9", "-c": f"{ra:.6f} {dec:+.6f}", "-c.rd": f"{_COMP_RADIUS_DEG}",
              "-out": "RAJ2000 DEJ2000 Vmag e_Vmag", "-out.max": "3000"}
    if v_target is not None:
        params["Vmag"] = f"{v_target - _COMP_DV:.2f}..{v_target + _COMP_DV:.2f}"
    for mirror in _VIZIER_MIRRORS:
        try:
            rows = parse_vizier_tsv(_http_text(f"https://{mirror}/viz-bin/asu-tsv", params))
        except Exception as e:
            if errors is not None:
                errors.append(f"{mirror}: {type(e).__name__}: {e}"[:160])
            continue
        stars = []
        for row in rows:
            try:
                v, err = float(row["Vmag"]), float(row.get("e_Vmag") or 0)
                if err <= _COMP_MAX_ERR:
                    stars.append((float(row["RAJ2000"]), float(row["DEJ2000"]), v))
            except (KeyError, ValueError):
                continue
        if stars:
            return stars, mirror
        if errors is not None:
            errors.append(f"{mirror}: no APASS star")
    return [], None


def aavso_vsp(star, errors=None):
    """The AAVSO's comparison stars for a variable (Variable Star Plotter):
    ((ra, dec) of the star, [(ra, dec, V, label)]) - (None, []) when not
    found. Chosen and checked by the AAVSO: the observers' own reference."""
    import json as _json
    try:
        data = _json.loads(_http_text(_VSP_URL, {"star": star, "fov": int(_COMP_RADIUS_DEG * 120),
                                                 "maglimit": 15, "format": "json"}))
    except Exception as e:
        if errors is not None:
            errors.append(f"AAVSO VSP: {type(e).__name__}: {e}"[:160])
        return None, []
    center = None
    try:
        center = (_sexagesimal(data["ra"], True), _sexagesimal(data["dec"], False))
    except (KeyError, ValueError, TypeError):
        pass
    comps = []
    for comp in data.get("photometry") or []:
        v = next((b.get("mag") for b in comp.get("bands") or [] if b.get("band") == "V"), None)
        try:
            comps.append((_sexagesimal(comp["ra"], True), _sexagesimal(comp["dec"], False), float(v),
                          str(comp.get("label") or comp.get("auid") or "")))
        except (KeyError, ValueError, TypeError):
            continue
    if not comps and errors is not None:
        errors.append("AAVSO VSP: no comparison star")
    return center, comps


AAVSO_CHART_MARK = "# AAVSO chart:"


def aavso_sequence(target_name, out_path):
    """The AAVSO's comparison sequence of a variable (VSP, its photometry
    table) written to out_path as findcompstars' CSV - the stars named by
    their AUID, their chart label and V error in two more columns, and the
    VSP chart ID in a "# AAVSO chart: <id>" line (user-asked Oct 2026: data
    sent to the AAVSO need its own comparison stars and the chart, a
    required CHART field of its AID file format). Returns (chart id, "") or
    (None, why)."""
    import json as _json
    star = simbad_name(target_name)
    try:
        data = _json.loads(_http_text(_VSP_URL, {"star": star, "fov": int(_COMP_RADIUS_DEG * 120),
                                                 "maglimit": 15, "format": "json"}))
    except Exception as e:
        return None, f"AAVSO VSP: {type(e).__name__}: {e}"[:200]
    chart = str(data.get("chartid") or "").strip()
    try:
        ra, dec = _sexagesimal(data["ra"], True), _sexagesimal(data["dec"], False)
    except (KeyError, ValueError, TypeError):
        found = vsx_star(star, timeout=15) or {}
        ra, dec = found.get("ra"), found.get("dec")
    rows = []
    for comp in data.get("photometry") or []:
        band = next((b for b in comp.get("bands") or [] if b.get("band") == "V"), None)
        try:
            rows.append((str(comp.get("auid") or comp.get("label")), _sexagesimal(comp["ra"], True),
                         _sexagesimal(comp["dec"], False), float(band["mag"]), str(comp.get("label") or ""),
                         band.get("error")))
        except (KeyError, ValueError, TypeError):
            continue
    if not chart or not rows or ra is None or dec is None:
        return None, "AAVSO VSP: " + ("no chart" if not chart else "no comparison star" if not rows else "star not found")
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        f.write(f"# Comparison stars for {star} from the AAVSO sequence (VSP photometry table)\n")
        f.write(f"{AAVSO_CHART_MARK} {chart}\n")
        writer = csv.writer(f)
        writer.writerow(["type", "name", "ra", "dec", "mag", "label", "mag_err"])
        writer.writerow(["Target", star, f"{float(ra):.6f}", f"{float(dec):.6f}", "", "", ""])
        for auid, cra, cdec, cv, label, err in rows:
            writer.writerow(["Comp1", auid, f"{cra:.6f}", f"{cdec:.6f}", f"{cv:.3f}", label,
                             "" if err in (None, "") else err])
    return chart, ""


def compstars_chart(path):
    """The AAVSO chart ID of a comparison stars CSV (aavso_sequence()), or ""."""
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.startswith(AAVSO_CHART_MARK):
                    return line[len(AAVSO_CHART_MARK):].strip()
                if not line.startswith("#"):
                    break
    except OSError:
        pass
    return ""


def online_compstars(target_name, out_path, sources=("apass", "vsp")):
    """Writes out_path as Siril's findcompstars does (type, name, ra, dec,
    mag; the target first) from APASS on a VizieR mirror, else the AAVSO's
    comparison stars. Returns the source ("APASS, vizier.cfa.harvard.edu" /
    "AAVSO VSP"), None when neither answered - `errors` then says why, in
    the second item."""
    errors = []
    star = simbad_name(target_name)
    found = vsx_star(star, timeout=15, errors=errors) or {}
    ra, dec, v = found.get("ra"), found.get("dec"), found.get("max")
    rows, source = [], None
    if "apass" in sources and ra is not None and dec is not None:
        comps, mirror = apass_from_mirrors(float(ra), float(dec), v, errors)
        if comps:
            rows = [(str(i), cra, cdec, cv) for i, (cra, cdec, cv) in enumerate(comps, 1)]
            source = f"APASS, {mirror}"
    if not rows and "vsp" in sources:
        center, comps = aavso_vsp(star, errors)
        if comps:
            ra, dec = (ra, dec) if ra is not None else (center or (None, None))
            rows = [(label or str(i), cra, cdec, cv) for i, (cra, cdec, cv, label) in enumerate(comps, 1)]
            source = "AAVSO VSP"
    if not rows or ra is None or dec is None:
        return None, "; ".join(errors) or "target not found"
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        f.write(f"# Comparison stars for {star} from {source} (findcompstars' server unreachable)\n")
        f.write(f"# Dwarfium Archive Selector: {len(rows)} stars, within {_COMP_RADIUS_DEG} deg\n")
        writer = csv.writer(f)
        writer.writerow(["type", "name", "ra", "dec", "mag"])
        writer.writerow(["Target", star, f"{float(ra):.6f}", f"{float(dec):.6f}", "" if v is None else v])
        for name, cra, cdec, cv in rows:
            writer.writerow(["Comp1", name, f"{cra:.6f}", f"{cdec:.6f}", f"{cv:.3f}"])
    return source, ""



# Comparison stars from Siril's local Gaia DR3 extract (no server - user-
# asked Oct 2026, Strasbourg down for days): its G magnitude and effective
# temperature, the colour BP-RP from Teff (Mucciarelli & Bellazzini 2020,
# dwarfs: 5040/Teff = 0.4929 + 0.5092 C - 0.0353 C^2), V = G - (G - V) with
# Gaia's own transformation (Riello et al. 2021: G - V = -0.02704 +
# 0.01424 C - 0.2156 C^2 + 0.01426 C^3) - a few hundredths of a magnitude,
# within their valid colours 0.39 < BP-RP < 1.5
_GAIA_MAX_COMPS = 70


def bp_rp_from_teff(teff):
    """BP-RP from Teff (K), None outside the relation's colours."""
    import math
    if not teff or teff <= 0:
        return None
    a, b, c = -0.0353, 0.5092, 0.4929 - 5040.0 / float(teff)
    disc = b * b - 4 * a * c
    if disc < 0:
        return None
    colour = (-b + math.sqrt(disc)) / (2 * a)
    return colour if 0.39 < colour < 1.5 else None


def v_from_gaia(g, bp_rp):
    return g - (-0.02704 + 0.01424 * bp_rp - 0.2156 * bp_rp ** 2 + 0.01426 * bp_rp ** 3)


def gaia_compstars(gaia_csv, star, ra, dec, v_target, out_path):
    """Writes out_path as findcompstars does from a conesearch -cat=localgaia
    CSV (ra, dec, mag = G, teff): the stars of known colour within _COMP_DV
    of the target's V, not the target itself, the _GAIA_MAX_COMPS nearest it.
    Returns how many."""
    import math
    rows = []
    with open(gaia_csv, encoding="utf-8") as f:
        for row in csv.DictReader(line for line in f if line.strip() and not line.startswith("#")):
            try:
                sra, sdec, g = float(row["ra"]), float(row["dec"]), float(row["mag"])
                colour = bp_rp_from_teff(float(row.get("teff") or 0))
            except (KeyError, ValueError):
                continue
            if colour is None:
                continue
            v = v_from_gaia(g, colour)
            if v_target is not None and abs(v - v_target) > _COMP_DV:
                continue
            dist = math.hypot((sra - ra) * math.cos(math.radians(dec)), sdec - dec)
            if dist < 10 / 3600:     # the target itself
                continue
            rows.append((dist, sra, sdec, v))
    rows.sort()
    rows = rows[:_GAIA_MAX_COMPS]
    if not rows:
        return 0
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        f.write(f"# Comparison stars for {star} from the local Gaia DR3 catalog (V from G and Teff, "
                "Riello et al. 2021 - findcompstars' server unreachable)\n")
        f.write(f"# Dwarfium Archive Selector: {len(rows)} stars\n")
        writer = csv.writer(f)
        writer.writerow(["type", "name", "ra", "dec", "mag"])
        writer.writerow(["Target", star, f"{ra:.6f}", f"{dec:.6f}", "" if v_target is None else v_target])
        for i, (_, sra, sdec, v) in enumerate(rows, 1):
            writer.writerow(["Comp1", f"G{i}", f"{sra:.6f}", f"{sdec:.6f}", f"{v:.3f}"])
    return len(rows)


def archived_compstars(target_name, roots, aavso=None):
    """The newest comparison_stars_<star>.csv archived by an earlier run
    (archive_photometry: _PHOTOMETRY/<star>/<session>/) under one of
    `roots`, or None - findcompstars' stars when the catalog server can't
    be reached (user-reported Oct 2026: VizieR down, a session measured
    before left unfinished). The same field gives the same stars.
    aavso: True, an AAVSO sequence's list only (its chart); False, any
    other (user-reported Nov 2026: "AAVSO sequence" unticked took the
    AAVSO list of the run before); None, either."""
    star = re.sub(r"[^\w.-]+", "_", simbad_name(target_name)) or "target"
    found = []
    for root in dict.fromkeys(r for r in roots if r):
        star_dir = os.path.join(root, PHOTOMETRY_DIR, star)
        try:
            sessions = os.listdir(star_dir)
        except OSError:
            continue
        for session in sessions:
            path = os.path.join(star_dir, session, f"comparison_stars_{star}.csv")
            if os.path.isfile(path) and (aavso is None or bool(compstars_chart(path)) == aavso):
                found.append((os.path.getmtime(path), path))
    return max(found)[1] if found else None


def _script_roots(lines):
    """The archive roots a photometry script names: its # PYTHON_PHOTOMETRY
    line's own (field 6) and # PYTHON_PHOTOMETRY_ROOTS' (the other drives)."""
    roots = []
    for raw in lines:
        line = raw.strip()
        if line.startswith("# PYTHON_PHOTOMETRY_ROOTS"):
            try:
                roots += json.loads(line[len("# PYTHON_PHOTOMETRY_ROOTS"):].strip() or "[]")
            except ValueError:
                pass
        elif line.startswith("# PYTHON_PHOTOMETRY ") or line == "# PYTHON_PHOTOMETRY":
            fields = line[len("# PYTHON_PHOTOMETRY"):].strip().split("|")
            if len(fields) > 5:
                roots.insert(0, fields[5])
    return roots


def archive_photometry(folder, seq_name, session_dir, target_name, extra=(), root="", failed=None,
                       keep_previous=False):
    """The light curve, the field survey and the comparison stars copied from
    the process folder to _PHOTOMETRY/<star>/<session folder>/ at the archive's root
    (`root`; without it, the session's parent folder - its grandparent when
    that is RESTACKED, STARTRAILS or Archive, as Scope Archive's
    astronomy_root()), named after the target too. Returns the folder, None
    when the session folder isn't reachable; a file that can't be written
    (open in Excel or an image viewer on Windows, user-reported Oct 2026)
    is left as it was and added to `failed` (name, error), the others copied.
    keep_previous: the folder's earlier files moved to previous/ first (one
    earlier run kept - Scope Archive's automatic photometry, user-asked Oct
    2026: no copy by hand before running again)."""
    if not session_dir or not os.path.isdir(session_dir):
        return None
    session_dir = os.path.normpath(session_dir)
    name = re.sub(r"[^\w.-]+", "_", os.path.basename(session_dir)) or "session"
    if not root or not os.path.isdir(root):
        root = os.path.dirname(session_dir)
        if os.path.basename(root).upper() in ("RESTACKED", "STARTRAILS", "ARCHIVE"):
            root = os.path.dirname(root)
    star = re.sub(r"[^\w.-]+", "_", target_name) or "target"
    out = os.path.join(root, PHOTOMETRY_DIR, star, name)
    os.makedirs(out, exist_ok=True)
    earlier = [f for f in os.listdir(out) if os.path.isfile(os.path.join(out, f))] if keep_previous else []
    if earlier:
        previous = os.path.join(out, "previous")
        shutil.rmtree(previous, ignore_errors=True)
        os.makedirs(previous, exist_ok=True)
        for f in earlier:
            try:
                shutil.move(os.path.join(out, f), os.path.join(previous, f))
            except OSError as e:     # open in another program: overwritten below, or reported
                if failed is not None:
                    failed.append((f, e))
    copies = {
        f"light_curve_{seq_name}.csv": f"light_curve_{star}.csv",
        f"light_curve_{seq_name}.png": f"light_curve_{star}.png",
        f"extrema_{seq_name}.csv": f"extrema_{star}.csv",
        "stars_variability.csv": f"stars_variability_{star}.csv",
        "stars_variability.png": f"stars_variability_{star}.png",
        "comparison_stars.csv": f"comparison_stars_{star}.csv",
    }
    pairs = [(os.path.join(folder, src), os.path.join(out, dst)) for src, dst in copies.items()]
    pairs += [(path, os.path.join(out, os.path.basename(path))) for path in extra if path]   # .ssf, build log
    for src, dst in pairs:
        if not os.path.isfile(src):
            # no extremum this time: an earlier run's is no longer this session's
            if os.path.basename(dst) == f"extrema_{star}.csv" and os.path.isfile(dst):
                try:
                    os.remove(dst)
                except OSError:
                    pass
            continue
        try:
            shutil.copy2(src, dst)
        except OSError as e:
            if failed is not None:
                failed.append((os.path.basename(dst), e))
    return out


def _read_photometry_csv(path):
    """(meta {"key": "value"} of its "# key: value" lines, header, rows) of a
    light curve or field survey CSV."""
    meta, header, rows = {}, None, []
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.reader(f):
            if not row:
                continue
            if row[0].startswith("#"):
                key, sep, value = row[0][1:].partition(":")
                if sep and len(row) == 1 and " " not in key.strip():
                    meta[key.strip()] = value.strip()
                continue
            if header is None:
                header = row
            else:
                rows.append(dict(zip(header, row)))
    return meta, header or [], rows


def combine_star_sessions(star_dir, other_roots=(), max_sep_arcsec=3.0):
    """The sessions of one star (_PHOTOMETRY/<star>/<session>/, user-requested
    Oct 2026) put together in star_dir: each session's magnitudes shifted by
    its offset to the reference session (the one with most points) - the
    weighted mean difference of the comparison stars both measured, matched
    by position (findcompstars numbers them differently from one session to
    the next), 3-sigma clipped. Writes combined_light_curve.csv (every point,
    its session and the offset applied), combined_sessions.csv and
    combined_light_curve.png. other_roots: the other backup drives' Astronomy
    roots (user-requested Oct 2026: one DWARF, one drive) - their
    _PHOTOMETRY/<star>/ sessions taken too, the results written in each of
    these star folders (Explore shows the same curve from any of them); a
    session on two drives counted once (its newer copy). Returns the summary
    lines; [] with fewer than two sessions."""
    import math
    import numpy as np
    star_dir = os.path.normpath(star_dir)
    star = os.path.basename(star_dir)
    star_dirs, unreachable = [star_dir], []
    for root in other_roots:
        other = os.path.normpath(os.path.join(root, PHOTOMETRY_DIR, star))
        if not os.path.isdir(root):
            unreachable.append(root)
        elif os.path.isdir(other) and os.path.normcase(other) not in {os.path.normcase(d) for d in star_dirs}:
            star_dirs.append(other)
    found = {}
    for directory in star_dirs:
        for name in os.listdir(directory):
            curve = os.path.join(directory, name, f"light_curve_{star}.csv")
            if os.path.isfile(curve) and (name not in found or
                                          os.path.getmtime(curve) > os.path.getmtime(found[name][1])):
                found[name] = (directory, curve)
    sessions = []
    for name in sorted(found):
        directory, curve = found[name]
        folder = os.path.dirname(curve)
        meta, _, rows = _read_photometry_csv(curve)
        points = []
        for r in rows:
            if (r.get("cloudy") or "").strip().lower() == "yes":   # a cloud: out of the combined curve
                continue
            try:
                t = float(r.get("HJD_UTC") or r["JD_UTC"])
                # A saturated target kept on request (target_saturated): drawn apart, out of the means
                points.append((t, float(r["mag"]), float(r["err"]), r.get("airmass", ""),
                               (r.get("target_saturated") or "").strip().lower() == "yes"))
            except (KeyError, ValueError):
                continue
        comps = []
        survey = os.path.join(folder, f"stars_variability_{star}.csv")
        if os.path.isfile(survey):
            for r in _read_photometry_csv(survey)[2]:
                try:
                    comps.append((float(r["ra"]), float(r["dec"]), float(r["mag"]), max(float(r["std"]), 1e-3)))
                except (KeyError, ValueError):
                    continue
        if points:
            sessions.append({"name": name, "meta": meta, "points": points, "comps": comps,
                             "drive": os.path.dirname(os.path.dirname(directory))})
    if len(sessions) < 2:
        return []

    ref = max(sessions, key=lambda s: len(s["points"]))
    ref_comps = np.array([c[:2] for c in ref["comps"]]) if ref["comps"] else np.zeros((0, 2))
    for s in sessions:
        s["offset"], s["n_common"] = 0.0, 0
        if s is ref:
            s["n_common"] = len(ref["comps"])
            continue
        diffs, weights = [], []
        for ra, dec, mag, std in s["comps"]:
            if not len(ref_comps):
                break
            sep = np.hypot((ref_comps[:, 0] - ra) * math.cos(math.radians(dec)), ref_comps[:, 1] - dec) * 3600
            i = int(np.argmin(sep))
            if sep[i] <= max_sep_arcsec:
                diffs.append(mag - ref["comps"][i][2])
                weights.append(1.0 / (std ** 2 + ref["comps"][i][3] ** 2))
        if len(diffs) >= 3:
            d, w = np.array(diffs), np.array(weights)
            keep = np.abs(d - np.median(d)) <= 3 * max(np.std(d), 1e-3)
            s["offset"] = float(np.average(d[keep], weights=w[keep]))
            s["n_common"] = int(keep.sum())

    def _label(s):
        date = s["name"].rsplit("_", 1)[-1][:16] if "_" in s["name"] else s["name"]
        return f"{s['meta'].get('instrument', '')} {date}".strip()

    out_csv = os.path.join(star_dir, "combined_light_curve.csv")
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([f"# {star.replace('_', ' ')}: {len(sessions)} sessions, magnitudes shifted to the "
                         f"reference session {ref['name']} by the comparison stars both measured"])
        writer.writerow(["session", "instrument", "HJD_UTC", "mag", "mag_raw", "err", "offset", "airmass",
                         "target_saturated"])
        for s in sessions:
            for t, mag, err, airmass, sat in s["points"]:
                writer.writerow([s["name"], s["meta"].get("instrument", ""), f"{t:.6f}", f"{mag - s['offset']:.4f}",
                                 f"{mag:.4f}", f"{err:.4f}", f"{s['offset']:+.4f}", airmass, "yes" if sat else ""])
    with open(os.path.join(star_dir, "combined_sessions.csv"), "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["session", "instrument", "filter", "exposure_s", "site", "points", "HJD_start", "HJD_end",
                         "mean_mag", "offset", "common_comparison_stars", "reference", "drive"])
        for s in sessions:
            times = [p[0] for p in s["points"]]
            mags = [p[1] for p in s["points"] if not p[4]] or [p[1] for p in s["points"]]
            writer.writerow([s["name"], s["meta"].get("instrument", ""), s["meta"].get("filter", ""),
                             s["meta"].get("exposure_s", ""), s["meta"].get("site", ""), len(times),
                             f"{min(times):.6f}", f"{max(times):.6f}", f"{np.mean(mags) - s['offset']:.4f}",
                             f"{s['offset']:+.4f}", s["n_common"], "yes" if s is ref else "", s["drive"]])

    summary = [f"Sessions of {star.replace('_', ' ')} put together: {len(sessions)} from {len(star_dirs)} drive(s) "
               f"-> {out_csv}"]
    if unreachable:   # one line: a user's database knew 10 drives, most unplugged (Oct 2026)
        summary.append(f"  {len(unreachable)} drive(s) not plugged in, their sessions not counted: "
                       + ", ".join(unreachable))
    for s in sessions:
        mags = np.array([p[1] for p in s["points"] if not p[4]] or [p[1] for p in s["points"]]) - s["offset"]
        n_sat = sum(1 for p in s["points"] if p[4])
        summary.append(f"  {_label(s)}: {len(s['points'])} points" + (f" ({n_sat} saturated)" if n_sat else "")
                       + f", mean {mags.mean():.3f}, "
                       + ("reference" if s is ref else
                          f"offset {s['offset']:+.3f} ({s['n_common']} comparison stars in common)"
                          if s["n_common"] >= 3 else "not aligned (fewer than 3 comparison stars in common)"))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        origin = math.floor(min(p[0] for s in sessions for p in s["points"]))
        fig, ax = plt.subplots(figsize=(10, 5.5), dpi=110)
        colours = plt.rcParams["axes.prop_cycle"].by_key()["color"]
        all_mags = []
        for k, s in enumerate(sessions):
            t = np.array([p[0] for p in s["points"]]) - origin
            m = np.array([p[1] for p in s["points"]]) - s["offset"]
            e = np.array([p[2] for p in s["points"]])
            sat = np.array([p[4] for p in s["points"]], dtype=bool)
            all_mags.extend(m[~sat])
            colour = colours[k % len(colours)]
            ax.errorbar(t[~sat], m[~sat], yerr=e[~sat], fmt="o", ms=3, lw=0.7, alpha=0.6, color=colour,
                        label=f"{_label(s)} ({int((~sat).sum())} pts, offset {s['offset']:+.3f})")
            if sat.any():
                ax.errorbar(t[sat], m[sat], yerr=e[sat], fmt="o", ms=4, lw=0.5, alpha=0.6, mfc="none", color=colour,
                            label=f"{_label(s)}, saturated ({int(sat.sum())}: too faint)")
        all_mags = np.array(all_mags) if all_mags else np.array([p[1] for s in sessions for p in s["points"]])
        ax.axhline(all_mags.mean(), color="#444444", ls="--", lw=1, label=f"mean {all_mags.mean():.3f}")
        ax.invert_yaxis()
        ax.set_xlabel(f"HJD (UTC) - {origin}")
        ax.set_ylabel("Magnitude (TG, green channel)")
        ax.set_title(f"{star.replace('_', ' ')} - {len(sessions)} sessions combined\n"
                     f"{len(all_mags)} points  ·  mean {all_mags.mean():.3f}  ·  std {all_mags.std():.3f}  ·  "
                     f"range {all_mags.min():.3f} – {all_mags.max():.3f}", fontsize=10)
        ax.grid(alpha=0.3)
        ax.legend(loc="best", fontsize=8)
        fig.tight_layout()
        png = os.path.join(star_dir, "combined_light_curve.png")
        fig.savefig(png)
        plt.close(fig)
        summary.append(f"  plot -> {png}")
    except Exception as e:
        summary.append(f"  combined plot not drawn: {e}")
    # The same results in the star's folder of each other drive
    for other in star_dirs[1:]:
        for name in ("combined_light_curve.csv", "combined_sessions.csv", "combined_light_curve.png"):
            try:
                if os.path.isfile(os.path.join(star_dir, name)):
                    shutil.copy2(os.path.join(star_dir, name), os.path.join(other, name))
            except OSError as e:
                summary.append(f"  not copied to {other}: {e}")
                break
    return summary


def flag_cloudy(n_comps, errors, comp_ratio=0.75, err_ratio=2.0):
    """The images hit by a cloud (or a plane), as booleans (user-requested
    Oct 2026: on DY Peg, frames 57-63 measured with 6 to 10 comparison stars
    instead of 16-17, errors two to three times larger, one check point 0.6
    mag off): fewer comparison stars than comp_ratio x the session's median,
    or an error above err_ratio x its median."""
    import numpy as np
    n = np.asarray(n_comps, dtype=float)
    e = np.asarray(errors, dtype=float)
    if n.size < 5:
        return np.zeros(n.size, dtype=bool)
    return (n < comp_ratio * np.median(n)) | (e > err_ratio * np.median(e))


def extremum_kind(vsx_type):
    """"min" for an eclipsing binary (VSX types E, EA, EB, EW, ELL...),
    "max" for the others (pulsating stars)."""
    return "min" if str(vsx_type or "").strip().upper().startswith(("E", "ELL")) else "max"


def _running_median(values, size=7):
    import numpy as np
    half = size // 2
    return np.array([np.median(values[max(0, i - half):i + half + 1]) for i in range(len(values))])


def _fourier_matrix(x, period, harmonics):
    import numpy as np
    phase = 2 * np.pi * x / period
    cols = [np.ones_like(x)]
    for j in range(1, harmonics + 1):
        cols += [np.cos(j * phase), np.sin(j * phase)]
    return np.array(cols).T


def _fit_fourier(x, m, w, period, harmonics):
    import numpy as np
    sw = np.sqrt(w)
    coef, *_ = np.linalg.lstsq(_fourier_matrix(x, period, harmonics) * sw[:, None], m * sw, rcond=None)
    return coef


def _extreme_of(xs, ys, kind):
    i = int(ys.argmin() if kind == "max" else ys.argmax())   # magnitudes: a maximum is the smallest
    return float(xs[i]), float(ys[i]), i


def _kwee_van_woerden(x, m, steps=None):
    """Kwee & van Woerden (1956): the time of a minimum from the symmetry
    of its branches, and its error. x, m: around the minimum, sorted. The
    branches resampled on an even grid; S(T), the mean squared difference of
    the magnitudes mirrored about T, for every trial T of the middle half,
    its smallest value refined by a parabola through it and its neighbours
    (user's RT And, Oct 2026: started from the faintest single point, noisy
    data gave no answer)."""
    import numpy as np
    if len(x) < 15:
        return None
    n = steps or int(min(max(len(x) // 2, 21), 201))
    grid = np.linspace(x[0], x[-1], n)
    mi = np.interp(grid, x, m)
    dt = grid[1] - grid[0]

    def s_of(k0):
        pairs = min(k0, n - 1 - k0)
        if pairs < 3:
            return None
        d = mi[k0 + 1:k0 + 1 + pairs] - mi[k0 - pairs:k0][::-1]
        return float((d ** 2).sum() / pairs)

    trials = range(n // 4, 3 * n // 4 + 1)
    values = {k: s_of(k) for k in trials}
    values = {k: v for k, v in values.items() if v is not None}
    if len(values) < 3:
        return None
    k0 = min(values, key=values.get)
    if k0 - 1 not in values or k0 + 1 not in values:
        return None        # at the edge of the trials: no minimum inside
    t = grid[[k0 - 1, k0, k0 + 1]]
    a, b, c = np.polyfit(t, [values[k0 - 1], values[k0], values[k0 + 1]], 2)
    if a <= 0:
        return None
    t0 = -b / (2 * a)
    z = max(len(x) / 4, 2)   # independent points (Kwee - van Woerden's Z)
    var = (4 * a * c - b * b) / (4 * a * a * (z - 1))
    return float(t0), float(np.sqrt(var)) if var > 0 else float(dt / 2)


def find_extrema(times, mags, errs, kind, period=None, epoch=None, boots=300, seed=1):
    """The maxima ("max") or minima ("min") inside the session (user-requested
    Oct 2026, issue #200, as done by hand on DY Peg 2026-10-27: Tmax HJD
    2461341.38110 +- 0.00034, O-C -1.1 min). times (HJD), mags, errs: the
    points kept (no saturated or cloudy image).

    - With a period: a Fourier series of the light curve, period fixed, 2 to
      4 harmonics, weighted by 1/err^2, for a pulsating star - every extremum
      of the fit with points on both sides; for an eclipsing binary, the
      faintest part near each predicted minimum (primary and secondary).
    - Each one refined on its own part of the curve (the points beyond half
      its depth): a degree 2-4 polynomial, and Kwee - van Woerden for a
      minimum. Errors by bootstrap.
    - With an epoch too: the predicted time (the nearest cycle; half a cycle
      for a secondary minimum) and O-C in minutes.

    Returns [{"time", "error", "mag", "method", "check", "cycle",
    "predicted", "o_c_min", "n", "secondary"}] ([] when no extremum lies
    inside the session), and the fitted curve for the plot (xs, ys) or
    None."""
    import numpy as np
    t, m, e = (np.asarray(v, dtype=float) for v in (times, mags, errs))
    order = np.argsort(t)
    t, m, e = t[order], m[order], np.maximum(e[order], 1e-4)
    if t.size < 15:
        return [], None
    origin = float(np.floor(t[0]))
    x = t - origin
    w = 1 / e ** 2
    smooth = _running_median(m, 7)
    span = x[-1] - x[0]
    rng = np.random.default_rng(seed)
    curve = None
    candidates = []
    fourier = None
    if period and kind == "max" and span >= 0.4 * period:
        harmonics = int(min(4, max(2, (t.size - 1) // 12)))
        coef = _fit_fourier(x, m, w, period, harmonics)
        xs = np.linspace(x[0], x[-1], 4000)
        ys = _fourier_matrix(xs, period, harmonics) @ coef
        curve = (xs + origin, ys)
        fourier = harmonics
        # its local maxima (smallest magnitudes) away from the ends
        for i in range(1, len(xs) - 1):
            if ys[i] < ys[i - 1] and ys[i] <= ys[i + 1]:
                candidates.append(xs[i])
    elif period and epoch and kind == "min":
        first = np.ceil((t[0] - epoch) / period * 2) / 2
        for cycle in np.arange(first, (t[-1] - epoch) / period + 1e-9, 0.5):
            guess = epoch + cycle * period - origin
            near = np.abs(x - guess) < 0.1 * period
            if near.sum() >= 5:
                candidates.append(float(x[near][smooth[near].argmax()]))
    else:
        candidates.append(_extreme_of(x, smooth, kind)[0])

    amplitude = float(np.percentile(m, 95) - np.percentile(m, 5))
    results = []
    for guess in candidates:
        i0 = int(np.abs(x - guess).argmin())
        level = smooth[i0]
        # its part of the curve: the points beyond half the depth, contiguous
        half = level + (0.5 * amplitude if kind == "max" else -0.5 * amplitude)
        inside = (smooth <= half) if kind == "max" else (smooth >= half)
        lo = hi = i0
        while lo > 0 and inside[lo - 1]:
            lo -= 1
        while hi < len(x) - 1 and inside[hi + 1]:
            hi += 1
        if period:   # not beyond a quarter of the cycle either side
            lo = max(lo, int(np.searchsorted(x, x[i0] - 0.25 * period)))
            hi = min(hi, int(np.searchsorted(x, x[i0] + 0.25 * period)) - 1)
        # points on both sides, and not the session's first or last ones
        if i0 - lo < 5 or hi - i0 < 5 or lo == 0 or hi == len(x) - 1:
            continue
        sel = slice(lo, hi + 1)
        xs_, ms_, ws_ = x[sel], m[sel], w[sel]
        degree = 4 if xs_.size >= 25 else 2

        def poly_time(xx, mm, ww):
            c = np.polyfit(xx - x[i0], mm, degree, w=np.sqrt(ww))
            grid = np.linspace(xx.min(), xx.max(), 4000)
            vals = np.polyval(c, grid - x[i0])
            tt, mag, k = _extreme_of(grid, vals, kind)
            return tt, mag, 0 < k < len(grid) - 1

        tp, mp, inner = poly_time(xs_, ms_, ws_)
        if not inner:
            continue
        idx = np.arange(xs_.size)
        boot = []
        for _ in range(boots):
            j = np.sort(rng.choice(idx, idx.size))
            if np.unique(xs_[j]).size > degree:
                boot.append(poly_time(xs_[j], ms_[j], ws_[j])[0])
        poly = (tp, float(np.std(boot)) if boot else None, mp)

        best = check = None
        if fourier:
            def fourier_time(xx, mm, ww):
                c = _fit_fourier(xx, mm, ww, period, fourier)
                grid = np.linspace(x[i0] - 0.2 * period, x[i0] + 0.2 * period, 4000)
                return _extreme_of(grid, _fourier_matrix(grid, period, fourier) @ c, kind)[:2]
            tf, mf = fourier_time(x, m, w)
            boot = []
            all_idx = np.arange(x.size)
            for _ in range(boots):
                j = rng.choice(all_idx, all_idx.size)
                boot.append(fourier_time(x[j], m[j], w[j])[0])
            best = (tf, float(np.std(boot)), mf, f"Fourier series, P fixed, {fourier} harmonics")
            check = (poly[0], poly[1], f"polynomial deg {degree}")
        elif kind == "min":
            kvw = _kwee_van_woerden(xs_, ms_)
            if kvw:
                best = (kvw[0], kvw[1], poly[2], "Kwee - van Woerden")
                check = (poly[0], poly[1], f"polynomial deg {degree}")
        if best is None:
            best = (poly[0], poly[1], poly[2], f"polynomial deg {degree}")
        time = best[0] + origin
        result = {"time": time, "error": best[1], "mag": best[2], "method": best[3],
                  "check": None if check is None else (check[0] + origin, check[1], check[2]),
                  "n": int(xs_.size), "cycle": None, "predicted": None, "o_c_min": None, "secondary": False}
        if period and epoch:
            step = 0.5 if kind == "min" else 1.0
            cycle = round((time - epoch) / period / step) * step
            result["cycle"] = cycle
            result["secondary"] = kind == "min" and cycle % 1 != 0
            result["predicted"] = epoch + cycle * period
            result["o_c_min"] = (time - result["predicted"]) * 1440
        if not any(abs(r["time"] - time) < 0.1 * (period or span) for r in results):
            results.append(result)
    return results, curve


def extrema_summary(results, kind, star, period=None, elements="", hjd_to_jd=0.0, hjd_to_bjd=0.0,
                    utc_offset_h=0.0, curve_points=0):
    """The extrema's lines for the log (see find_extrema())."""
    from datetime import datetime as _dt, timedelta as _td
    word = "maximum" if kind == "max" else "minimum"
    if not results:
        why = "fewer than 15 points" if curve_points < 15 else "none inside the session (on its edges or outside)"
        return [f"  time of {word}: {why}"]
    lines = []
    for r in results:
        utc = _dt(2000, 1, 1, 12) + _td(days=r["time"] - hjd_to_jd - 2451545.0)
        local = utc + _td(hours=utc_offset_h or 0.0)
        label = ("secondary " if r["secondary"] else "primary " if kind == "min" and r["cycle"] is not None else "") + word
        err = "" if r["error"] is None else f" ± {r['error']:.5f} d (± {r['error'] * 1440:.1f} min)"
        lines.append(f"  {label}: HJD {r['time']:.5f}{err}, BJD_TDB {r['time'] + hjd_to_bjd:.5f}, "
                     f"{utc:%H:%M:%S} UTC ({local:%H:%M:%S} local), mag {r['mag']:.3f} - {r['method']}, {r['n']} points")
        if r["check"]:
            c = r["check"]
            diff = (c[0] - r["time"]) * 86400
            lines.append(f"    {c[2]}: HJD {c[0]:.5f}" + ("" if c[1] is None else f" ± {c[1]:.5f}")
                         + f" ({diff:+.0f} s)")
        if r["o_c_min"] is not None:
            lines.append(f"    O-C {r['o_c_min']:+.1f} min (predicted HJD {r['predicted']:.5f}, cycle {r['cycle']:g}"
                         + (f", {elements}" if elements else "") + ")")
        elif not period:
            lines.append("    no known period: local fit of the session's "
                         + ("brightest" if kind == "max" else "faintest") + " part only")
    return lines


def write_extrema_csv(path, results, kind, star, period=None, epoch=None, elements="", hjd_to_jd=0.0,
                      hjd_to_bjd=0.0, utc_offset_h=0.0):
    from datetime import datetime as _dt, timedelta as _td
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([f"# {star}: times of {'maximum' if kind == 'max' else 'minimum'}, HJD UTC / BJD TDB"])
        if period:
            writer.writerow([f"# elements: P {period} d" + (f", epoch {epoch}" if epoch else "")
                             + (f" ({elements})" if elements else "")])
        writer.writerow(["type", "HJD_UTC", "HJD_err_d", "err_min", "BJD_TDB", "UTC", "local", "mag", "method",
                         "points", "cycle", "predicted_HJD", "O_C_min", "check_method", "check_HJD", "check_err_d"])
        for r in results:
            utc = _dt(2000, 1, 1, 12) + _td(days=r["time"] - hjd_to_jd - 2451545.0)
            c = r["check"] or (None, None, "")
            writer.writerow([
                ("II" if r["secondary"] else "I") if kind == "min" else "max",
                f"{r['time']:.6f}", "" if r["error"] is None else f"{r['error']:.6f}",
                "" if r["error"] is None else f"{r['error'] * 1440:.2f}",
                f"{r['time'] + hjd_to_bjd:.6f}", f"{utc:%Y-%m-%d %H:%M:%S}",
                f"{utc + _td(hours=utc_offset_h or 0.0):%Y-%m-%d %H:%M:%S}", f"{r['mag']:.4f}", r["method"], r["n"],
                "" if r["cycle"] is None else f"{r['cycle']:g}",
                "" if r["predicted"] is None else f"{r['predicted']:.6f}",
                "" if r["o_c_min"] is None else f"{r['o_c_min']:+.2f}",
                c[2], "" if c[0] is None else f"{c[0]:.6f}", "" if c[1] is None else f"{c[1]:.6f}"])


def plot_light_curve(rows, png, target_name, check_label=None, bin_size=3, target_v=None, check_v=None,
                     extrema=None, curve=None):
    """The light curve as a PNG, as in V. Lecomte's DY Peg procedure (user-
    requested Oct 2026): the target's magnitude against HJD (JD when not
    computed) with its error bars, the check star's, magnitudes growing
    downwards; beyond 15 points, means of bin_size points over them. The
    mean magnitudes (weighted by the errors) as dashed lines, with the
    catalogue's V when known (target_v, check_v), and the target's scatter
    and range under the title (user-requested Oct 2026). Cloudy images
    (rows[13]) drawn apart, out of the means; extrema / curve
    (find_extrema()): the fitted curve and each time of maximum / minimum
    with its error."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    times = np.array([r[2] if r[2] is not None else r[1] for r in rows])
    label_time = "HJD (UTC)" if all(r[2] is not None for r in rows) else "JD (UTC)"
    origin = float(np.floor(times.min()))
    x = times - origin
    mags, errs = np.array([r[4] for r in rows]), np.array([r[5] for r in rows])
    # Saturated target (kept on request): drawn apart, out of the mean and the statistics
    sat = np.array([bool(r[12]) if len(r) > 12 else False for r in rows])
    cloud = np.array([bool(r[13]) if len(r) > 13 else False for r in rows]) & ~sat
    good = ~sat & ~cloud
    if not good.any():
        good = np.ones(len(rows), dtype=bool)

    def _mean(values, errors):
        weights = 1.0 / np.maximum(errors, 1e-4) ** 2
        return float(np.average(values, weights=weights)), float(1.0 / np.sqrt(weights.sum()))

    def _v(value):
        return "" if value is None else f", V {float(value):.2f}"

    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=110)
    ax.errorbar(x[good], mags[good], yerr=errs[good], fmt="o", ms=3, lw=0.8, color="#1f5fbf", alpha=0.55,
                label=target_name)
    if sat.any():
        ax.errorbar(x[sat], mags[sat], yerr=errs[sat], fmt="o", ms=4, lw=0.6, mfc="none", color="#e08a00",
                    alpha=0.8, label=f"{target_name}, saturated ({int(sat.sum())}: too faint)")
    if cloud.any():
        ax.errorbar(x[cloud], mags[cloud], yerr=errs[cloud], fmt="x", ms=5, lw=0.6, color="#808080",
                    alpha=0.8, label=f"{target_name}, cloudy ({int(cloud.sum())}: left out)")
    mean, mean_err = _mean(mags[good], errs[good])
    ax.axhline(mean, color="#1f5fbf", ls="--", lw=1,
               label=f"{target_name} mean {mean:.3f} ± {mean_err:.3f}{_v(target_v)}")
    stats = [f"{int(good.sum())} points" + (f" + {int(sat.sum())} saturated" if sat.any() else "")
             + (f" + {int(cloud.sum())} cloudy" if cloud.any() else ""),
             f"mean {mean:.3f}", f"std {mags[good].std():.3f}",
             f"range {mags[good].min():.3f} – {mags[good].max():.3f}"]
    if check_label:
        keep = [i for i, r in enumerate(rows) if r[8] is not None and not cloud[i]]
        cx = np.array([x[i] for i in keep])
        cm = np.array([rows[i][8] for i in keep])
        ce = np.array([rows[i][9] for i in keep])
        if cm.size:
            ax.errorbar(cx, cm, yerr=ce, fmt="s", ms=3, lw=0.8, color="#c03030", alpha=0.45, label=check_label)
            check_mean, _ = _mean(cm, ce)
            ax.axhline(check_mean, color="#c03030", ls="--", lw=1,
                       label=f"check mean {check_mean:.3f}{_v(check_v)}")
            stats.append(f"check std {cm.std():.3f}")
    if good.sum() > 15 and bin_size > 1:
        gx, gm = x[good], mags[good]
        n = len(gx) // bin_size * bin_size
        bx = gx[:n].reshape(-1, bin_size).mean(axis=1)
        bm = gm[:n].reshape(-1, bin_size).mean(axis=1)
        be = gm[:n].reshape(-1, bin_size).std(axis=1) / np.sqrt(bin_size)
        ax.errorbar(bx, bm, yerr=be, fmt="o", ms=5, lw=1.2, color="#0b2f6b", label=f"{target_name}, mean of {bin_size}")
    if curve is not None:
        ax.plot(np.asarray(curve[0]) - origin, curve[1], color="#2a9d4b", lw=1.4, label="fit")
    for ext in extrema or []:
        xt = ext["time"] - origin
        if ext.get("error"):
            ax.axvspan(xt - ext["error"], xt + ext["error"], color="#2a9d4b", alpha=0.15)
        text = f"HJD {ext['time']:.5f}" + (f" ± {ext['error'] * 1440:.1f} min" if ext.get("error") else "")
        if ext.get("o_c_min") is not None:
            text += f", O-C {ext['o_c_min']:+.1f} min"
        ax.axvline(xt, color="#2a9d4b", ls=":", lw=1.2, label=text)
    ax.invert_yaxis()
    ax.set_xlabel(f"{label_time} - {origin:.0f}")
    ax.set_ylabel("Magnitude (TG, green channel)")
    # The statistics under the title: in the plot they hid points
    ax.set_title(f"{target_name} - differential photometry\n" + "  ·  ".join(stats), fontsize=10)
    ax.grid(alpha=0.3)
    ax.legend(loc="best", fontsize=9)
    fig.tight_layout()
    fig.savefig(png)
    plt.close(fig)


def dwarf_platesolve_args(path):
    """platesolve's -focal= / -pixelsize= for the green-extracted image (half
    the size, pixels twice as large) when the FITS header has no FOCALLEN /
    XPIXSZ (DWARF II tele), else [] - Siril reads them from the header and
    doubles the pixel size itself when extracting the green channel."""
    cards = {key: value for _, key, value, _ in read_fits_cards(path)}
    if cards.get("FOCALLEN") and cards.get("XPIXSZ"):
        return []
    try:
        scale = _D2_PLATE_SCALE_BY_WIDTH.get(int(cards.get("NAXIS1", 0)))
    except ValueError:
        scale = None
    if not scale:
        return []
    pixel_um = 2 * scale * _D2_TELE_FOCAL_MM / 206.265
    return [f"-focal={_D2_TELE_FOCAL_MM:g}", f"-pixelsize={pixel_um:.3f}"]


def session_geometry(sess):
    """(width, height, plate scale in arcsec/px or None) of the first light
    FITS that can be read of a megastack session (its "lights" list), None when
    none can. The scale from FOCALLEN / XPIXSZ, else (old DWARF II firmware) from
    the image width. HaRGB combination (Dec 2026): two Dwarfs on the same target
    can point within 0.5 deg of each other and still differ in pixel scale (a
    Mini against a D3), so the field offset alone isn't enough to choose between
    star registration and plate solving."""
    for path in (sess.get("lights") or [])[:3]:
        try:
            cards = {key: value for _, key, value, _ in read_fits_cards(path)}
            width, height = int(cards["NAXIS1"]), int(cards["NAXIS2"])
        except (OSError, KeyError, ValueError):
            continue
        scale = None
        try:
            focal, pixel = float(cards.get("FOCALLEN") or 0), float(cards.get("XPIXSZ") or 0)
            if focal > 0 and pixel > 0:
                scale = 206.265 * pixel / focal
        except ValueError:
            pass
        if scale is None:
            scale = _D2_PLATE_SCALE_BY_WIDTH.get(width)
        return width, height, scale
    return None


def session_optics(sess):
    """(focal length mm, pixel size um) from the first readable light of a
    megastack session, None when not in its header."""
    for path in (sess.get("lights") or [])[:3]:
        try:
            cards = {key: value for _, key, value, _ in read_fits_cards(path)}
            focal, pixel = float(cards.get("FOCALLEN") or 0), float(cards.get("XPIXSZ") or 0)
        except (OSError, ValueError):
            continue
        if focal > 0 and pixel > 0:
            return focal, pixel
    return None


def platesolve_args(sessions, optics=True):
    """Arguments for Siril's platesolve of ONE image of these sessions: the
    pointing "RA,DEC" in degrees (the megastack JSON gives RA in hours), and
    its own focal length / pixel size. seqplatesolve takes those of the FIRST
    image of the sequence for all of them: a D3 stack in a sequence with a Mini
    one isn't solved (user's M 42 log, Dec 2026), so each image is solved
    alone before the sequence is built."""
    args = []
    ras = [sess["ra"] for sess in sessions if sess.get("ra") is not None]
    decs = [sess["dec"] for sess in sessions if sess.get("dec") is not None]
    if ras and decs:
        ra = sum(ras) / len(ras)
        ra = ra * 15.0 if ra <= 24.0 else ra
        args.append(f"{ra:.5f},{sum(decs) / len(decs):+.5f}")
    if optics:
        for sess in sessions:
            found = session_optics(sess)
            if found:
                args += [f"-focal={found[0]:g}", f"-pixelsize={found[1]:g}"]
                break
    return args + ["-catalog=localgaia", "-noflip"]


def same_geometry(sessions, tolerance=0.02):
    """True when every session in `sessions` has the same image size and plate
    scale (within tolerance), False when two differ, None when one can't be
    read. All the sessions of both groups, not the first of each: a filter
    group can hold a D3 and a Mini (user's M 42 megastack, Dec 2026)."""
    geometries = [session_geometry(sess) for sess in sessions]
    if not geometries or any(g is None for g in geometries):
        return None
    first = geometries[0]
    for g in geometries[1:]:
        if g[:2] != first[:2]:
            return False
        if g[2] is not None and first[2] is not None and abs(g[2] - first[2]) > tolerance * max(g[2], first[2]):
            return False
    return True


def is_restacked(sess):
    """A RESTACKED_ session (or any already-stacked one): a result of an earlier
    stack, not raw lights."""
    return bool(sess.get("pre_stacked")) or str(sess.get("session_name", "")).startswith("RESTACKED_")


def separate_restacked(groups):
    """({filter: sessions}, {filter: skipped sessions}): RESTACKED_ sessions are
    never stacked together with normal ones. They are an earlier stack of lights
    that are, most of the time, in the normal sessions too (counted twice), and
    they can't go through calibrate / debayer. A filter that holds both keeps
    the normal sessions; the RESTACKED_ ones are returned apart, to be reported.
    A filter made of RESTACKED_ sessions only is left as it is."""
    clean, skipped = {}, {}
    for flt, sessions in groups.items():
        restacked = [sess for sess in sessions if is_restacked(sess)]
        raw = [sess for sess in sessions if not is_restacked(sess)]
        if restacked and raw:
            clean[flt], skipped[flt] = raw, restacked
        else:
            clean[flt] = list(sessions)
    return clean, skipped


def split_groups_by_geometry(groups):
    """({group: [sessions]}, {group: filter}) from {filter: [sessions]}: a
    filter whose sessions don't share the same image size / plate scale (a D3
    and a Mini on the same target - user's M 42 megastack, Dec 2026) is split
    into one group per instrument ("Astro_Dwarf3", "Astro_Dwarf_Mini"): their
    frames can't go in one calibrate / register sequence, nor share a master
    dark. A filter that is homogeneous keeps its name. The geometry is read in
    the lights; when one can't be read in a filter the sessions are split by
    the Dwarf's name instead."""
    split, origin = {}, {}
    for flt, sessions in groups.items():
        geometries = [session_geometry(sess) for sess in sessions]
        classes = {}
        for sess, geo in zip(sessions, geometries):
            if all(g is not None for g in geometries):
                key = (geo[0], geo[1], None if geo[2] is None else round(geo[2], 1))
            else:
                key = ("dwarf", str(sess.get("dwarf") or ""))
            classes.setdefault(key, []).append(sess)
        if len(classes) <= 1:
            split[flt], origin[flt] = list(sessions), flt
            continue
        for members in classes.values():
            label = re.sub(r"[^A-Za-z0-9]+", "_", str(members[0].get("dwarf") or "scope")).strip("_") or "scope"
            name, n = f"{flt}_{label}", 2
            while name in split:
                name, n = f"{flt}_{label}_{n}", n + 1
            split[name], origin[name] = members, flt
    return split, origin


def win_long_path(filepath):
    if os.name == 'nt': 
        filepath_str = str(filepath) 
        if filepath_str.startswith('\\\\?\\'): 
            return filepath_str # already in long path format 
        else: 
            return '\\\\?\\' + os.path.abspath(filepath_str)
    else: return str(filepath)

def photometry_script(data, cwd, star, utc_offset, log=print, warn=print, resume=False,
                      keep_saturated=False, aavso=False):
    """The photometry script of a single session (data: its siril_session.json,
    its lights copied to <cwd>/lights, darks to darks/, the flat to flats/):
    calibration with the master dark, green channel (AAVSO TG band of these
    colour sensors), plate solve of every image, comparison stars (Siril's
    findcompstars, or the AAVSO's sequence when aavso), then the differential
    photometry in Python (ScriptRunner) - light_curve_<sequence>.csv in the
    process folder. Shared by the "📈 Photometry" option and Scope Archive's
    automatic photometry (Siril driven through pySiril). resume /
    keep_saturated: a bool, or a function asked with the green images found /
    the saturation level. Returns (ssf_path, lines). Requires Siril 1.4.0+."""
    lights_dir = os.path.join(cwd, "lights")
    lights = sorted(
        os.path.join(lights_dir, f) for f in os.listdir(lights_dir)
        if f.lower().endswith((".fits", ".fit", ".fts"))
    ) if os.path.isdir(lights_dir) else []
    if not lights:
        raise ValueError("No light FITS directly in lights/ (a mosaic session can't be measured).")
    session = data.get("session", {})
    site = data.get("site") if isinstance(data.get("site"), dict) and data["site"].get("lat") is not None else None
    first = {key: value for _, key, value, _ in read_fits_cards(lights[0])}
    fixed = sum(1 for f in lights if fix_dwarf_date_obs(f))
    if fixed:
        log(f"[photometry] DATE-OBS of {fixed} light(s) moved back by EXPTIME "
            "(the DWARF writes the end of the exposure).")
    # The frames the DWARF rejected (failed_ in front of the name): the images
    # are numbered by Siril, so their mid-exposure times (as the measure
    # computes them) are kept to flag them in the CSV
    failed_jds = []
    for f in lights:
        if os.path.basename(f).lower().startswith(FAILED_PREFIX):
            try:
                failed_jds.append(float(_read_frame(f, utc_offset, with_data=False)[2].jd))
            except Exception:
                pass
    sidecar = os.path.join(cwd, FAILED_FRAMES_FILE)
    if failed_jds:
        with open(sidecar, "w", encoding="utf-8") as fh:
            json.dump(sorted(failed_jds), fh)
        log(f"[photometry] {len(failed_jds)} failed frame(s) included (flagged failed_frame in the CSV).")
    elif os.path.exists(sidecar):
        os.remove(sidecar)

    darks_dir = os.path.join(cwd, "darks")
    n_darks = len([
        f for f in os.listdir(darks_dir) if f.lower().endswith((".fits", ".fit", ".fts"))
    ]) if os.path.isdir(darks_dir) else 0
    # The flat (user-asked Oct 2026: copied to flat/ by Prepare for Siril -
    # the DWARF's factory calibration, one master per gain - but left out
    # of the photometry): used when its size is the lights'. Not bias-
    # subtracted: on a differential measure its offset changes the
    # vignetting correction by a few percent, alike for the target and
    # its neighbours
    flat_name, flat_dir, flats = "flats", "", []
    for name in ("flats", "flat"):   # JSON Button writes flats/, Prepare for Siril flat/
        folder = os.path.join(cwd, name)
        found = sorted(f for f in os.listdir(folder)
                       if f.lower().endswith((".fits", ".fit", ".fts"))) if os.path.isdir(folder) else []
        if found:
            flat_name, flat_dir, flats = name, folder, found
            break

    if flats:
        flat_cards = {key: value for _, key, value, _ in read_fits_cards(os.path.join(flat_dir, flats[0]))}
        size = lambda c: (str(c.get("NAXIS1", "")).strip(), str(c.get("NAXIS2", "")).strip())
        if size(flat_cards) != size(first):
            log(f"[photometry] flat left out: {flats[0]} is {'x'.join(size(flat_cards))}, "
                f"the lights {'x'.join(size(first))}")
            flats = []
    n_flats = len(flats)
    calibrated = bool(n_darks or n_flats)
    proc = os.path.join(cwd, "process")
    seq = "Green_pp_light" if calibrated else "Green_light"

    lines = [
        f"# Dwarfium photometry — {star} — {session.get('date', '')[:16]} — {session.get('dwarf', '')}",
        f"# {len(lights)} light(s), {n_darks} dark(s), {n_flats} flat(s) — generated by Dwarfium Archive Selector",
        "requires 1.4.0",
        "setext fit",
        f'cd "{cwd}"',
        "",
        "# Convert light frames",
        "cd lights",
        # link, not convert: the lights not copied once more (Naztronomy's
        # Smart Telescope script, user-shared Oct 2026: 509 images took
        # about 40 GB) - Siril copies when it can't link
        "link light -out=../process",
        "cd ..",
        "",
    ]
    if n_darks:
        lines += [
            "# Convert darks",
            "cd darks",
            "convert dark -out=../process",
            "cd ..",
            "",
        ]
    if n_flats:
        lines += [
            "# Convert flats",
            f"cd {flat_name}",
            "convert flat -out=../process",
            "cd ..",
            "",
        ]
    lines += ["cd process", ""]
    if n_flats >= 2:
        lines += ["# Master flat", "stack flat rej 3 3 -norm=mul -out=master_flat", ""]
    elif n_flats == 1:
        lines += ["# The DWARF's master flat", "load flat_00001", "save master_flat", ""]
    if n_darks >= 2:
        lines += ["# Master dark", "stack dark rej 3 3 -nonorm -out=master_dark", ""]
    elif n_darks == 1:
        lines += ["# Single pre-stacked dark used as master dark", "load dark_00001", "save master_dark", ""]
    if calibrated:
        options = (" -dark=master_dark -cc=dark" if n_darks else "") + (" -flat=master_flat" if n_flats else "")
        lines += [
            "# " + " and ".join(w for w, n in (("Dark", n_darks), ("flat", n_flats)) if n).capitalize()
            + " calibration, kept as CFA",
            f"calibrate light{options} -cfa",
            f"# PYTHON_CLEANUP_SEQ {proc}|light_",
            "",
            "# Green channel of the CFA images (AAVSO TG band)",
            "seqextract_Green pp_light",
            f"# PYTHON_CLEANUP_SEQ {proc}|pp_light_",
            "",
        ]
    else:
        lines += [
            "# No dark nor flat: green channel of the raw CFA images (AAVSO TG band)",
            "seqextract_Green light",
            f"# PYTHON_CLEANUP_SEQ {proc}|light_",
            "",
        ]
    # Resumed after a stop (user-reported Oct 2026: Siril closed at image 95
    # of 509, after 15 minutes of calibration and green channel): the
    # green images all there, those steps skipped - the plate solve skips
    # the images already solved
    green = [f for f in os.listdir(proc) if f.startswith("Green_pp_light_" if calibrated else "Green_light_")
             and f.lower().endswith((".fit", ".fits"))] if os.path.isdir(proc) else []
    # Asked unless "Resume (keep the files)" was just chosen at the JSON's
    # load (user-reported Oct 2026: asked twice)
    if len(green) >= len(lights) and (resume(len(green)) if callable(resume) else resume):
        start = lines.index("# Convert light frames")
        lines = lines[:start] + ["# Resumed: calibration and green channel of an earlier run kept",
                                 "cd process", ""]
    # From Python (# PYTHON_PLATESOLVE): seqplatesolve first, run by
    # _siril_cmd - the script's window kept alive, the time shown (it
    # stayed frozen through its minutes on a 141-image session, user-
    # reported Oct 2026) -, then image by image what it left unsolved.
    # -noflip: each image saved as it is, its solution with it
    solve_args = ["-noflip"] + dwarf_platesolve_args(lights[0])
    # A session without a target (manual pointing: "Unknown", RA = DEC = 0
    # in the header - the user's DY Peg data, Oct 2026): Siril starts its
    # plate solve from the header's coordinates, so the star's are given -
    # VSX's, in degrees (the archive's may be in hours)
    center = _header_center(first)
    if center is None:
        found = vsx_star(star) or {}
        ra, dec = found.get("ra"), found.get("dec")
        if ra is not None and dec is not None:
            solve_args.insert(0, f"{float(ra):.5f},{float(dec):+.5f}")
        else:
            warn(
                f"No coordinates in the FITS header and {star} not found (VSX): the plate solve will "
                "likely fail. Point the session at the star, or check its name.",
            )
    solve_args = " ".join(solve_args)
    data_max = fits_data_max(lights[0])
    saturation = _DWARF_12BIT_PHOT_MAX if data_max is not None and data_max <= _DWARF_12BIT_MAX else 0
    keep_saturated = bool(saturation) and bool(keep_saturated(saturation) if callable(keep_saturated)
                                               else keep_saturated)
    lines += [
        "# Plate solve of every image (saved with its solution): the sequence by",
        "# seqplatesolve, then one by one what it left unsolved - each image",
        "# measured with its own solution, no registration: the dithering doesn't matter",
        f"# PYTHON_PLATESOLVE {proc}|{seq}|{solve_args}",
        "",
        *(["# Comparison stars: the AAVSO's sequence (VSP photometry table) and its chart,",
           "# to send the light curve to the AAVSO",
           f"# PYTHON_AAVSO_SEQUENCE {star}|comparison_stars.csv"]
          if aavso else
          ["# Comparison stars (APASS catalog, Internet), on the first solved image",
           "# (loaded by the plate solve step)",
           f'findcompstars "{star}" -out=comparison_stars.csv']),
        "",
        "# Differential photometry in Python (not Siril's light_curve): the target",
        "# and comparison stars at their coordinates in each image, times at",
        "# mid-exposure in JD, HJD and BJD"
        + (f", stars above {saturation} ADU left out (12-bit data)" if saturation else ""),
        f"# DATE-OBS taken as UTC{utc_offset:+g} h (the DWARF's local time)",
        "# Results then archived at the archive's root: _PHOTOMETRY/<star>/<session folder>/,",
        "# and the star's sessions put together with those of the other drives:",
        f"# PYTHON_PHOTOMETRY_ROOTS {json.dumps(data.get('photometry_roots') or [])}",
        f"# PYTHON_PHOTOMETRY_OPTIONS {json.dumps({'keep_saturated': keep_saturated})}",
        f"# PYTHON_PHOTOMETRY {proc}|{seq}|{saturation}|{utc_offset:g}|{session.get('session_dir') or ''}"
        f"|{data.get('astronomy_root') or ''}"
        + (f"|{site['lat']}|{site['lon']}|{(site.get('name') or '').replace('|', ' ')}" if site else ""),
        "",
        f"# Result: {os.path.join(proc, 'light_curve_' + seq + '.csv')}",
        "cd ..",
    ]

    star_safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in star)
    ssf_path = os.path.join(cwd, f"01_photometry_{star_safe}.ssf")
    with open(ssf_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    log(f"Photometry script saved: {ssf_path}")
    return ssf_path, lines


FAILED_PREFIX = "failed_"
FAILED_FRAMES_FILE = "failed_frames.json"   # in the working directory: mid-exposure JD of each failed frame


def failed_light_files(session_dir, lights=()):
    """The frames the DWARF rejected from its stack (failed_*.fits) in a
    session's folder (not a mosaic's), minus those already in `lights`."""
    if not session_dir or not os.path.isdir(session_dir) or "_MOSAIC_" in str(session_dir).upper():
        return []
    have = {os.path.basename(f) for f in lights}
    return sorted(
        os.path.join(session_dir, f) for f in os.listdir(session_dir)
        if f.lower().startswith(FAILED_PREFIX) and f.lower().endswith((".fits", ".fit", ".fts"))
        and f not in have
    )


def _is_failed_frame_mid(mid_jd, failed_jds, tol=6e-6):
    """True when mid_jd is within tol days (about 0.5 s) of a failed frame's."""
    return any(abs(mid_jd - j) <= tol for j in failed_jds)


class Target:
    """Target Class contains the targets from the Dwarfium archives with their sessions"""

    def __init__(self, target):
        self.target = target
        self.sessions = []

    def add_session(self, session):
        self.sessions.append(session)

    def __repr__(self):
        return str(self)

    def __str__(self):
        return f"{self.target}: {len(self.sessions)} sessions"


class Session:
    """Session Class contains the information of the single session"""

    def __init__(self, path, cam, target, exp, gain, date):
        self.cam = cam
        self.target = target
        self.exposure = exp
        self.gain = gain
        self.date = date
        self.thumbnail = os.path.join(path, "stacked.jpg")
        self.ra = None
        self.dec = None
        self.min_temp = None
        self.max_temp = None
        # ValueError when it isn't a date: the folder is skipped (parse_foldername)
        self.prettydate = datetime.strptime(date, "%Y-%m-%d-%H-%M-%S-%f")

        self.calendardate = datetime(
            self.prettydate.year,
            self.prettydate.month,
            self.prettydate.day,
            self.prettydate.hour,
            self.prettydate.minute,
        )
        self.path = path
        self.ir = "unknown"
        self.taken = 0
        self.stacked = 0

    def __str__(self):
        return "'{}' with {}, {}s/{}g on {}".format(
            self.target, self.cam.lower(), self.exposure, self.gain, self.date
        )


class CopyMultiThread(QThread):
    """Copy files from multiple source→dest pairs in the background."""
    progress = pyqtSignal(int)
    done     = pyqtSignal(int)

    def __init__(self, pairs):
        """pairs: list of (src_path, dest) tuples.
        dest may be a directory OR a full destination file path (used to rename
        files on copy and avoid collisions between sessions)."""
        QThread.__init__(self, None)
        self.pairs = pairs

    def run(self):
        done = 0
        for src, dest in self.pairs:
            root, ext = os.path.splitext(dest)
            if ext:
                # dest is a full file path — create its parent dir
                os.makedirs(os.path.dirname(dest), exist_ok=True)
            else:
                # dest is a directory
                os.makedirs(dest, exist_ok=True)
            try:
                print(f"COPY:\n  {src}\n  -> {dest}")
                shutil.copy2(win_long_path(src), win_long_path(dest))
            except Exception as e:
                import traceback
                print(traceback.format_exc())
                raise
            done += 1
            self.progress.emit(done)
        self.done.emit(done)


class MosaicTileExtractThread(QThread):
    """Extract/copy already-stacked RESTACKED_ tile FITS files into a single
    working folder, ready for astrometric mosaic stitching in Siril.

    Each tile (a session whose name starts with "RESTACKED_") contributes
    either:
      - one stacked-16*.fits file directly in its session_dir, or
      - one or more stacked-16*.fits files packed inside a stacked-16*.zip
        at the root of its session_dir, if the session name contains
        "_MOSAIC_" (the session itself was a multi-panel mosaic capture
        that got pre-stacked panel by panel).
    Tiles are renamed with a session index prefix to avoid collisions.
    """
    progress = pyqtSignal(int)
    done     = pyqtSignal(int, list)  # (tile_count, error_messages)

    def __init__(self, sessions, dest_dir):
        QThread.__init__(self, None)
        self.sessions = sessions
        self.dest_dir = dest_dir

    def run(self):
        os.makedirs(self.dest_dir, exist_ok=True)
        tile_count = 0
        errors = []

        for s_idx, sess in enumerate(self.sessions, 1):
            session_dir  = sess.get("session_dir") or ""
            session_name = sess.get("session_name") or os.path.basename(session_dir)
            is_mosaic    = "_MOSAIC_" in session_name.upper()

            if not os.path.isdir(session_dir):
                errors.append(f"{session_name}: folder not found ({session_dir})")
                continue

            try:
                if is_mosaic:
                    zips = sorted(
                        f for f in os.listdir(session_dir)
                        if f.lower().startswith("stacked-16") and f.lower().endswith(".zip")
                    )
                    if not zips:
                        errors.append(f"{session_name}: no stacked-16*.zip found")
                        continue
                    zip_path = os.path.join(session_dir, zips[0])
                    with zipfile.ZipFile(zip_path, "r") as zf:
                        fits_members = [
                            m for m in zf.namelist()
                            if os.path.basename(m).lower().startswith("stacked-16")
                            and os.path.basename(m).lower().endswith((".fits", ".fit", ".fts"))
                        ]
                        if not fits_members:
                            errors.append(f"{session_name}: zip contains no stacked-16 FITS")
                            continue
                        for m_idx, member in enumerate(sorted(fits_members), 1):
                            ext = os.path.splitext(member)[1]
                            dest_name = f"tile{s_idx:02d}_{m_idx:02d}{ext}"
                            dest_path = os.path.join(self.dest_dir, dest_name)
                            with zf.open(member) as src_f, open(dest_path, "wb") as dst_f:
                                shutil.copyfileobj(src_f, dst_f)
                            tile_count += 1
                            self.progress.emit(tile_count)
                else:
                    fits_files = sorted(
                        f for f in os.listdir(session_dir)
                        if f.lower().startswith("stacked-16")
                        and f.lower().endswith((".fits", ".fit", ".fts"))
                    )
                    if not fits_files:
                        errors.append(f"{session_name}: no stacked-16*.fits found")
                        continue
                    src_path = os.path.join(session_dir, fits_files[0])
                    ext = os.path.splitext(fits_files[0])[1]
                    dest_name = f"tile{s_idx:02d}{ext}"
                    dest_path = os.path.join(self.dest_dir, dest_name)
                    shutil.copy2(win_long_path(src_path), win_long_path(dest_path))
                    tile_count += 1
                    self.progress.emit(tile_count)
            except Exception as e:
                errors.append(f"{session_name}: {e}")

        self.done.emit(tile_count, errors)


class CopyThread(QThread):
    """Thread to copy the files in the background, otherise the progress bar would not update"""

    progress = pyqtSignal(int)
    done = pyqtSignal(int)

    def __init__(self, files, dest):
        QThread.__init__(self, None)
        self.files = files
        self.dest = dest

    def run(self):
        done = 0
        for f in self.files:
            shutil.copy2(win_long_path(f), win_long_path(self.dest))
            done += 1
            self.progress.emit(done)
        self.done.emit(done)


def close_dialog(self):
    try:
        self.siril.disconnect()
    except Exception:
        pass  # Ignore disconnect errors
    self.close()


class PreprocessingInterface(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} - v{VERSION}")
        self.initialization_successful = False

        self.siril = s.SirilInterface()

        # declare internal members
        self.archive_dir = None
        self.targets = []
        self.target_list = []
        self.selected_target = None
        self.selected_sessions = []

        try:
            self.siril.connect()
            self.siril.log("Connected to Siril", LogColor.GREEN)
        except s.SirilConnectionError:
            self.siril.log("Failed to connect to Siril", LogColor.RED)
            self.close_dialog()
            return

        try:
            self.siril.cmd("requires", "1.3.6")
        except s.CommandError:
            self.close_dialog()
            return

        self.fits_extension = self.siril.get_siril_config("core", "extension")
        # home directory is unchanged
        self.home_directory = self.siril.get_siril_wd()
        self.current_working_directory = self.siril.get_siril_wd()
        self.cwd_label = self.current_working_directory

        # Assigns collected_lights directory to store all pp_lights files
        self.collected_lights_dir = os.path.join(
            self.current_working_directory, "collected_lights"
        )
        # Stores the last loaded siril_megastack.json data, so the mosaic
        # builder (RESTACKED tiles) can reuse it without reloading the file
        self._last_megastack_data = None
        # Stores the (ssf_path, lines) of the last generated stack/combine
        # scripts, so the "Build Sessions" button can run them directly
        # without re-reading the .ssf files from disk
        self._last_generated_scripts = []
        self._mosaic_include_stacks = []
        self._last_json_path = None
        # Stores the last loaded siril_session.json (single session), for
        # the optional photometry script generated after the copy
        self._last_session_data = None
        # defaults for presets
        self.load_presets()
        self.create_widgets()
        self.initialization_successful = True  # Flag to track successful initialization

    def create_path_widgets(self, main_layout):
        """create Path box widgets"""
        paths_group = QGroupBox("Current paths:")
        cwd_layout = QVBoxLayout()
        cwd_label = QLabel(f"Current working directory: {self.cwd_label}")
        cwd_layout.addWidget(cwd_label)

        # Label with Archive path
        archive_layout = QHBoxLayout()
        self.archive_label = QLabel(f"Selected archive directory: {self.archive_dir}")
        if self.archive_dir is None or not os.path.exists(self.archive_dir):
            self.archive_label.setStyleSheet("QLabel {color: #FF0000};")
        else:
            self.archive_label.setStyleSheet("QLabel {color: #00FF00};")
        archive_layout.addWidget(self.archive_label)

        # chose archive path button
        archive_choose_btn = QPushButton("Change")
        archive_choose_btn.setMinimumWidth(80)
        archive_choose_btn.setMaximumWidth(80)
        archive_choose_btn.setMinimumHeight(35)
        archive_choose_btn.clicked.connect(self.chose_archive)
        archive_layout.addWidget(archive_choose_btn)
        # Refresh button
        refresh_btn = QPushButton("Refresh")
        refresh_btn.setMinimumWidth(80)
        refresh_btn.setMaximumWidth(80)
        refresh_btn.setMinimumHeight(35)
        refresh_btn.clicked.connect(lambda: self.scan_archive(self.archive_dir))
        archive_layout.addWidget(refresh_btn)

        cwd_layout.addLayout(archive_layout)
        paths_group.setLayout(cwd_layout)
        main_layout.addWidget(paths_group)

    def create_list_widgets(self, main_layout):
        """create widgets with the listboxes for targets and sessions"""
        files_layout = QVBoxLayout()
        list_group = QGroupBox("Targets and Session in Dwarf Archive:")
        list_layout = QHBoxLayout()
        # Listbox for targets (left)
        self.target_listbox = QListWidget()
        self.target_listbox.setMaximumWidth(300)
        self.target_listbox.itemSelectionChanged.connect(self.target_selected)
        list_layout.addWidget(self.target_listbox)

        right_layout = QVBoxLayout()
        right_info = QHBoxLayout()
        self.thumb = QLabel()
        self.thumb.setMinimumHeight(160)
        self.thumb.setMaximumHeight(160)
        self.thumb.setMinimumWidth(300)
        self.thumb.setMaximumWidth(300)
        right_info.addWidget(self.thumb)

        self.info_box = QTextEdit(readOnly=True)
        self.info_box.setMinimumHeight(self.thumb.height())
        self.info_box.setMaximumHeight(self.thumb.height())
        # self.info_box.setMaximumWidth(300)
        right_info.addWidget(self.info_box)

        right_layout.addLayout(right_info)
        # Listbox for sessions
        self.session_listbox = QListWidget()
        self.session_listbox.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.session_listbox.itemSelectionChanged.connect(self.session_selected)
        right_layout.addWidget(self.session_listbox)
        list_layout.addLayout(right_layout)

        list_group.setLayout(list_layout)
        files_layout.addWidget(list_group)
        main_layout.addWidget(list_group)

    def create_bottom_widgets(self, main_layout):
        """create the widgets for the bottom part - progress bar and action buttons"""
        button_layout = QHBoxLayout()
        button_layout.setContentsMargins(
            0, 15, 0, 0
        )  # Add top margin to separate from content
        # Second row: the mosaic options on the left, the variable star tools
        # on the right - on one row with the buttons, they overlapped
        # (user-reported Oct 2026: ~1500 px needed in a 750 px window)
        option_layout = QHBoxLayout()
        variable_layout = QHBoxLayout()

        help_btn = QPushButton("?")
        help_btn.setMinimumWidth(35)
        help_btn.setMaximumWidth(35)
        help_btn.setMinimumHeight(35)
        help_btn.clicked.connect(self.show_help)
        button_layout.addWidget(help_btn)

        # progressbar for copy operation
        self.progressbar = QProgressBar()
        self.progressbar.setTextVisible(False)
        self.progressbar.setMinimumHeight(35)
        self.progressbar.setMinimum(0)
        self.progressbar.setMaximum(1)
        self.progressbar.setValue(0)
        button_layout.addWidget(self.progressbar)

        # label showing number of files to copy
        self.progress_label = QLabel("0 / 0")
        self.progress_label.setMinimumWidth(100)
        self.progress_label.setMaximumWidth(100)
        self.progress_label.setMinimumHeight(35)
        self.progress_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        button_layout.addWidget(self.progress_label)

        # copy button
        self.copy_btn = QPushButton("Copy")
        self.copy_btn.setMinimumHeight(35)
        self.copy_btn.setMinimumWidth(80)
        self.copy_btn.setMaximumWidth(80)
        self.copy_btn.setDisabled(True)
        self.copy_btn.clicked.connect(self.start_copy)
        button_layout.addWidget(self.copy_btn)

        # Load from Dwarfium JSON button
        self.json_btn = QPushButton("📡 Load Dwarfium JSON")
        self.json_btn.setMinimumHeight(35)
        self.json_btn.setMinimumWidth(160)
        self.json_btn.setToolTip(
            "Load a siril_session.json generated by Dwarfium Scope Archive\n"
            "to copy lights + darks + biases + flats into Siril working folders."
        )
        self.json_btn.clicked.connect(self.load_dwarfium_json)
        button_layout.addWidget(self.json_btn)

        # Photometry option (variable stars): with a single siril_session.json,
        # generate a light-curve script instead of stacking (see
        # _generate_photometry_script)
        self.photometry_checkbox = QCheckBox("📈 Photometry")
        self.photometry_checkbox.setToolTip(
            "Variable star photometry for a single siril_session.json:\n"
            "after the copy, a 01_photometry_*.ssf script is generated instead of\n"
            "stacking - calibration, green channel (AAVSO TG band), plate solve of\n"
            "every image, comparison stars (findcompstars), differential photometry.\n"
            "Run it with Build Sessions. Requires Siril 1.4.0+ and Internet."
        )
        variable_layout.addWidget(self.photometry_checkbox)

        # The AAVSO's own comparison sequence (VSP) instead of findcompstars':
        # the session can then be sent to the AAVSO (its chart ID kept)
        self.aavso_checkbox = QCheckBox("AAVSO sequence")
        self.aavso_checkbox.setToolTip(
            "Photometry with the AAVSO's comparison stars (VSP photometry table)\n"
            "and its chart ID: needed to send the light curve to the AAVSO\n"
            "(Explore's Photometry tab in Scope Archive exports its AID file).\n"
            "Not every star has a sequence: the script then says so and stops."
        )
        variable_layout.addWidget(self.aavso_checkbox)

        # The frames the DWARF left out of its stack (failed_ prefix): fine for
        # photometry, each image being measured alone (suggested by a user, Nov 2026)
        self.failed_checkbox = QCheckBox("Include failed frames")
        self.failed_checkbox.setToolTip(
            "Photometry only: also measure the frames the DWARF rejected from its stack\n"
            "(failed_*.fits). Each image is measured on its own plate solve, so a frame\n"
            "that did not align for stacking is usually still usable.\n"
            "They are flagged in the CSV (failed_frame = yes), and the cloudy / FWHM\n"
            "checks still apply to them. Not for mosaics."
        )
        variable_layout.addWidget(self.failed_checkbox)

        # Exposure check: a few test frames of the variable star measured, to
        # choose the exposure / gain of the photometry session
        self.exposure_btn = QPushButton("🔆 Check exposure")
        self.exposure_btn.setMinimumHeight(35)
        self.exposure_btn.setToolTip(
            "Measure the variable star in a few test frames (raw FITS):\n"
            "its peak against the 12-bit saturation, its S/N, saturated comparison\n"
            "stars, and the longest exposure at that gain. Plate solve and\n"
            "findcompstars: Siril 1.4.0+ and Internet."
        )
        self.exposure_btn.clicked.connect(self.check_exposure)
        variable_layout.addWidget(self.exposure_btn)

        # Run the generated .ssf stack/combine scripts directly in Siril
        self.build_sessions_btn = QPushButton("🚀 Build Sessions")
        self.build_sessions_btn.setMinimumHeight(35)
        self.build_sessions_btn.setMinimumWidth(150)
        self.build_sessions_btn.setToolTip(
            "Run the generated 01_stack_*.ssf (and 02_combine_*.ssf if any)\n"
            "scripts directly in this Siril session, instead of having to\n"
            "open and run the .ssf file(s) manually."
        )
        self.build_sessions_btn.setDisabled(True)
        self.build_sessions_btn.clicked.connect(self.build_sessions_from_scripts)
        button_layout.addWidget(self.build_sessions_btn)

        # Build mosaic from RESTACKED tiles (astrometric stitching)
        self.mosaic_btn = QPushButton("🧩 Build Mosaic (RESTACKED)")
        self.mosaic_btn.setMinimumHeight(35)
        self.mosaic_btn.setMinimumWidth(180)
        self.mosaic_btn.setToolTip(
            "From the loaded siril_megastack.json, extract the already-stacked\n"
            "RESTACKED_ sessions (debayered FITS, single or _MOSAIC_ zip) and\n"
            "stitch them together using Siril's astrometric mosaic alignment\n"
            "(seqplatesolve + seqapplyreg -framing=max + stack -maximize)."
        )
        self.mosaic_btn.setDisabled(True)
        self.mosaic_btn.clicked.connect(self.build_mosaic_from_restacked)
        button_layout.addWidget(self.mosaic_btn)

        # Feathering option for the mosaic stack (smooths the seam between
        # overlapping tiles — see Siril's -feather=N stack option)
        self.feather_checkbox = QCheckBox("Feather edges")
        self.feather_checkbox.setToolTip(
            "Blend overlapping tile edges with a soft gradient instead of a\n"
            "hard cut, to hide visible seams caused by sky background or\n"
            "gradient differences between tiles. Usually not needed, but\n"
            "try it if you see a visible line where tiles meet."
        )
        self.feather_checkbox.stateChanged.connect(
            lambda state: self.feather_spinbox.setEnabled(state == Qt.CheckState.Checked.value)
        )
        option_layout.addWidget(self.feather_checkbox)

        self.feather_spinbox = QSpinBox()
        self.feather_spinbox.setRange(1, 2000)
        self.feather_spinbox.setValue(100)
        self.feather_spinbox.setSuffix(" px")
        self.feather_spinbox.setMinimumWidth(80)
        self.feather_spinbox.setMaximumWidth(80)
        self.feather_spinbox.setEnabled(False)
        self.feather_spinbox.setToolTip("Width (in pixels) of the feathered blend zone.")
        option_layout.addWidget(self.feather_spinbox)

        # HaRGB blend (third row, own layout: the second row is already full).
        # On the stretched images (each channel stretched before the blend):
        #   R = max(Astro_R, Ha * ha_gain)
        #   G = Astro_G + OIII * oiii_g
        #   B = Astro_B + OIII * oiii_b
        # (the formula of a PixInsight HaRGB workflow shared by a user, Dec 2026)
        hargb_layout = QHBoxLayout()
        hargb_label = QLabel("HaRGB blend:")
        hargb_layout.addWidget(hargb_label)

        self.ha_blend_label = QLabel("Ha gain (R):")
        self.ha_blend_label.setToolTip(
            "R = max(Astro_R, Ha × gain), on stretched images.\n"
            "1.00 = Ha as it is wherever it is brighter than the broadband red;\n"
            "below 1: Ha kept more discreet."
        )
        hargb_layout.addWidget(self.ha_blend_label)

        self.ha_blend_spinbox = QDoubleSpinBox()
        self.ha_blend_spinbox.setRange(0.0, 2.0)
        self.ha_blend_spinbox.setSingleStep(0.05)
        self.ha_blend_spinbox.setValue(1.0)
        self.ha_blend_spinbox.setDecimals(2)
        self.ha_blend_spinbox.setMinimumWidth(70)
        self.ha_blend_spinbox.setMaximumWidth(70)
        self.ha_blend_spinbox.setToolTip(self.ha_blend_label.toolTip())
        hargb_layout.addWidget(self.ha_blend_spinbox)

        oiii_g_label = QLabel("OIII → G:")
        oiii_g_label.setToolTip("G = Astro_G + OIII × this value (stretched images).")
        hargb_layout.addWidget(oiii_g_label)
        self.oiii_g_spinbox = QDoubleSpinBox()
        self.oiii_g_spinbox.setRange(0.0, 1.0)
        self.oiii_g_spinbox.setSingleStep(0.01)
        self.oiii_g_spinbox.setValue(0.05)
        self.oiii_g_spinbox.setDecimals(2)
        self.oiii_g_spinbox.setMinimumWidth(70)
        self.oiii_g_spinbox.setMaximumWidth(70)
        self.oiii_g_spinbox.setToolTip(oiii_g_label.toolTip())
        hargb_layout.addWidget(self.oiii_g_spinbox)

        oiii_b_label = QLabel("OIII → B:")
        oiii_b_label.setToolTip("B = Astro_B + OIII × this value (stretched images).")
        hargb_layout.addWidget(oiii_b_label)
        self.oiii_b_spinbox = QDoubleSpinBox()
        self.oiii_b_spinbox.setRange(0.0, 1.0)
        self.oiii_b_spinbox.setSingleStep(0.01)
        self.oiii_b_spinbox.setValue(0.10)
        self.oiii_b_spinbox.setDecimals(2)
        self.oiii_b_spinbox.setMinimumWidth(70)
        self.oiii_b_spinbox.setMaximumWidth(70)
        self.oiii_b_spinbox.setToolTip(oiii_b_label.toolTip())
        hargb_layout.addWidget(self.oiii_b_spinbox)

        # Stars kept apart (StarNet): the blend on the starless broadband,
        # the stars put back at the end with a screen blend
        self.starless_checkbox = QCheckBox("Separate stars (StarNet)")
        self.starless_checkbox.setToolTip(
            "HaRGB only. Runs Siril's starnet on the broadband image, blends the\n"
            "narrowband into the starless image and puts the stars back with a\n"
            "screen blend at the end: natural star colours whatever the Ha.\n"
            "Needs StarNet set up in Siril (Preferences). Off by default."
        )
        hargb_layout.addWidget(self.starless_checkbox)

        # Gradient removal on the linear images, before the stretch / blend
        self.subsky_checkbox = QCheckBox("Remove gradient")
        self.subsky_checkbox.setChecked(True)
        self.subsky_checkbox.setToolTip(
            "HaRGB only. Siril's subsky (degree 1 polynomial) on the aligned broadband,\n"
            "Ha and OIII, before the stretch and the blend. A sky gradient in the Ha\n"
            "(or in the broadband red) otherwise shows as a red tint on one side of\n"
            "the final image, as max(R, Ha) keeps whichever is brighter."
        )
        hargb_layout.addWidget(self.subsky_checkbox)
        hargb_layout.addStretch()
        self._hargb_layout = hargb_layout

        # close button
        close_button = QPushButton("Close")
        close_button.setMinimumWidth(100)
        close_button.setMinimumHeight(35)
        close_button.clicked.connect(self.close_dialog)
        button_layout.addWidget(close_button)

        main_layout.addLayout(button_layout)

        option_layout.addStretch()
        variable_label = QLabel("Variable stars:")
        option_layout.addWidget(variable_label)
        option_layout.addLayout(variable_layout)
        main_layout.addLayout(option_layout)
        main_layout.addLayout(self._hargb_layout)

    def create_widgets(self):
        """Creates the UI widgets using PyQt6."""

        # Main layout
        main_widget = QWidget()
        self.setMinimumSize(1000, 680)  # the three rows of buttons (was 750 x 600: they overlapped)
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        main_layout.setContentsMargins(12, 6, 12, 12)
        main_layout.setSpacing(6)

        copyright = QLabel("(c) Stefan Schmidt-Bilkenroth, 2026")
        copyright.setStyleSheet("QLabel {font-size: 10px; color: grey}")
        copyright.setAlignment(Qt.AlignmentFlag.AlignRight)
        main_layout.addWidget(copyright)

        self.create_path_widgets(main_layout)

        self.create_list_widgets(main_layout)
        self.create_bottom_widgets(main_layout)
        self.scan_archive(self.archive_dir)

    def select_folder(self, start_dir):
        """folder selection for the Dwarfium archive"""
        if start_dir is None or not os.path.exists(start_dir):
            start_dir = self.current_working_directory
        selected_dir = QFileDialog.getExistingDirectory(
            self,
            "Select Archive directory",
            start_dir,
        )
        return selected_dir

    def chose_archive(self):
        """function to chose Dwarfium archive"""
        archive_dir = self.select_folder(self.archive_dir)
        if archive_dir is None:
            # do not update if file selector has been cancelled
            return
        self.archive_dir = archive_dir
        self.archive_label.setText(self.archive_dir)
        self.archive_label.setStyleSheet("QLabel {color: #FF0000};")
        self.save_presets()
        self.scan_archive(self.archive_dir)
        return

    def scan_archive(self, archive_dir=None):
        """scan the archive path for subdirectories matching Dwarf naming scheme"""
        self.siril.log(
            f"Running script version {VERSION} with arguments:\n"
            f"archive_dir: {archive_dir}",
            LogColor.GREEN,
        )
        start_dir = archive_dir
        if archive_dir is None or not os.path.exists(archive_dir):
            archive_dir = None
            start_dir = self.current_working_directory

        if archive_dir is None:
            archive_dir = self.select_folder(start_dir)

        self.archive_dir = archive_dir
        sessions = self.parse_filetree(self.archive_dir)
        self.targets = self.get_targets(sessions)
        self.refresh_target_list()

        self.siril.cmd("close")

    def ask(self, title, msg):
        """helper displaying a Question Message Box"""
        reply = QMessageBox.question(
            self,
            title,
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return reply

    def progress_update(self, value):
        """callback for progress update emitted from Copy QThread"""
        self.progressbar.setValue(value)
        self.progress_label.setText(
            f"{self.progressbar.value()} / {self.progressbar.maximum()}"
        )

    def progress_done(self, value):
        """callback for progress completed emitted from Copy QThread"""
        self.copy_btn.setDisabled(False)
        self.progressbar.setValue(0)
        self.progressbar.setMaximum(1)
        self.progress_label.setText("completed")

        reply = QMessageBox.question(
            self,
            "File copy complete",
            f"{value} files have been copied to {os.path.join(self.current_working_directory, 'lights')}",
            buttons=QMessageBox.StandardButton(
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Close
            ),
            defaultButton=QMessageBox.StandardButton.Ok,
        )
        if reply == QMessageBox.StandardButton.Close:
            self.close_dialog()

    def _start_photometry_from_session(self):
        """Copy + Photometry: the session folder alone, without a JSON."""
        if len(self.selected_sessions) != 1:
            QMessageBox.warning(self, "Photometry", "Select exactly one session.")
            return
        session = self.selected_sessions[0]
        skip = ("stacked", "pp_", "r_pp_", "dsl_", "failed_")
        lights = sorted(
            os.path.join(session.path, f) for f in os.listdir(session.path)
            if f.lower().endswith((".fits", ".fit", ".fts")) and not f.lower().startswith(skip)
        )
        if self.failed_checkbox.isChecked():
            lights += failed_light_files(session.path, lights)
        if not lights:
            QMessageBox.warning(self, "Photometry", "No light FITS in this session.")
            return

        data = {
            "session": {"target": session.target, "date": session.date, "session_dir": session.path},
            "astronomy_root": self.archive_dir,
        }
        self._last_session_data = data
        self._last_megastack_data = None
        self._last_json_path = None
        self._last_generated_scripts = []
        self.build_sessions_btn.setDisabled(True)

        if self._earlier_photometry_run(len(lights)) and self.ask(
            "Resume?",
            "The working directory holds an earlier photometry run.\n"
            "Resume it? (Yes only if it is this same session)",
        ) == QMessageBox.StandardButton.Yes:
            self._resume_photometry = True
            try:
                self._copy_from_json_done(0)
            finally:
                self._resume_photometry = False
            return

        fits_filter = "FITS files (*.fits *.fit *.fts)"
        darks, _ = QFileDialog.getOpenFileNames(
            self, f"Darks for {session.exposure}s gain {session.gain} (Cancel: none)",
            self.archive_dir, fits_filter)
        flat, _ = QFileDialog.getOpenFileName(
            self, f"Flat for gain {session.gain}, filter {session.ir} (Cancel: none)",
            self.archive_dir, fits_filter)

        self._start_copy_from_json(lights, darks, None, None, flat_file=flat or None)

    def start_copy(self):
        if self.photometry_checkbox.isChecked():
            self._start_photometry_from_session()
            return
        # a plain copy: no script left from an earlier load
        self._last_generated_scripts = []
        self.build_sessions_btn.setDisabled(True)

        """action for copy button - clean current lights and start copy operation"""
        lights_dir = os.sep.join([self.current_working_directory, "lights"])
        process_dir = os.sep.join([self.current_working_directory, "process"])

        # check if lights dir contains files and ask for confirmation to delete them
        if os.path.exists(lights_dir):
            file_cnt = len(os.listdir(lights_dir))

            if file_cnt > 0:
                self.progressbar.setMaximum(0)
                self.progress_label.setText("cleanup")

                reply = self.ask(
                    "Delete existing lights?",
                    f'This operation will delete {file_cnt} files in\n"{lights_dir}".\nProceed?',
                )
                if reply != QMessageBox.StandardButton.Yes:
                    # abort procesing, when not confirmed
                    return
                shutil.rmtree(lights_dir)

        # create new lights dir and delete process dir, when there is one
        os.mkdir(lights_dir)
        if os.path.exists(process_dir):
            self._release_working_dir()
            shutil.rmtree(process_dir)

        # collect all the files that will get copied
        all_files = []
        for session in self.selected_sessions:
            src = session.path
            files = os.listdir(src)
            for f in files:
                if f.startswith(session.target) and f.endswith(".fits"):
                    all_files.append(os.sep.join([src, f]))
        # prepare progress bar
        self.progressbar.setMaximum(len(all_files))
        self.progressbar.setValue(0)
        self.progress_label.setText(f"0 / {len(all_files)}")
        # prepare and start background thread to actually copy the files
        # This need to be done in a backgrond thread, otherwise the progressbar does not update
        self.copyThread = CopyThread(files=all_files, dest=lights_dir)
        self.copyThread.progress.connect(self.progress_update)
        self.copyThread.done.connect(self.progress_done)
        self.copy_btn.setDisabled(True)
        self.copyThread.start()
        return

    def close_help(self):
        """action for close help button"""
        self.help_window.close()

    def show_help(self):
        """show help, which is provided in Markdown syntax in the beginning of the script"""
        self.help_window = QDialog(self)
        self.help_window.setModal(True)
        self.help_window.setWindowTitle("Dwarfium Archive Selector Help")
        self.help_window.setMinimumSize(750, 600)

        help_layout = QVBoxLayout()
        help_text = QTextEdit(readOnly=True)
        help_text.setMarkdown(HELP_MD)
        help_layout.addWidget(help_text)

        help_close = QPushButton("Close")
        help_close.setMinimumHeight(35)
        help_close.setMinimumWidth(80)
        help_close.setMaximumWidth(80)
        help_close.clicked.connect(self.close_help)
        help_layout.addWidget(help_close)
        self.help_window.setLayout(help_layout)
        self.help_window.exec()

    def load_dwarfium_json(self):
        """Load a siril_session.json or siril_megastack.json produced by Dwarfium Scope Archive."""
        json_path, _ = QFileDialog.getOpenFileName(
            self,
            "Load Dwarfium Session JSON",
            "",
            "JSON files (*.json);;All files (*.*)",
        )
        if not json_path:
            return

        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not read JSON:\n{e}")
            return

        # ── Megastack JSON ─────────────────────────────────────────────────
        if data.get("type") == "megastack":
            self._last_json_path = json_path
            self._last_session_data = None
            self._load_megastack_json(data)
            return
        self._last_session_data = data

        # ── Single session JSON (original behaviour) ────────────────────────
        session  = data.get("session", {})
        lights   = data.get("lights", [])
        darks    = data.get("darks", {}).get("files", [])
        bias_dir = data.get("bias_dir")
        flat_dir = data.get("flat_dir")

        # Photometry with the frames the DWARF rejected (failed_): the session
        # JSON leaves them out, they are added from the session's folder
        n_failed = 0
        if self.photometry_checkbox.isChecked() and self.failed_checkbox.isChecked():
            extra = failed_light_files(session.get("session_dir", ""), lights)
            n_failed = len(extra)
            lights = lights + extra

        # Summary dialog
        dark_status = data.get("darks", {}).get("status", "none")
        temp_match  = data.get("darks", {}).get("temp_match", False)
        dark_info   = f"{len(darks)} dark(s) [{dark_status}{'  ✅ temp match' if temp_match else '  ⚠️ closest temp'}]"
        bias_info   = os.path.basename(data.get("bias_file") or bias_dir or "") or "❌ not found"
        flat_info   = os.path.basename(data.get("flat_file") or flat_dir or "") or "❌ not found"

        msg = (
            f"Session: {session.get('target', 'Unknown')}  —  {session.get('date', '')[:10]}\n"
            f"Dwarf: {session.get('dwarf', '')}  |  "
            f"exp={session.get('exp_s')}s  gain={session.get('gain')}  filter={session.get('ir_filter', '')}\n\n"
            f"Lights:  {len(lights)} file(s)"
            + (f" (including {n_failed} failed frame(s))" if n_failed else "") + "\n"
            f"Darks:   {dark_info}\n"
            f"Biases:    {bias_info}\n"
            f"Flats:    {flat_info}\n\n"
            f"Siril home: {self.current_working_directory}\n\n"
            f"Files will be copied into:\n"
            f"  lights/  darks/  biases/  flats/"
        )

        # An earlier photometry run of this session stopped (user-reported Oct
        # 2026: at image 95 of 509): its lights and green images kept, the
        # script made again - the copy would delete process/ first
        if self.photometry_checkbox.isChecked() and self._earlier_photometry_run(len(lights)):
            box = QMessageBox(self)
            box.setWindowTitle("Load Dwarfium Session")
            box.setText(msg + "\n\nThe working directory already holds these lights and the green images of an "
                        "earlier photometry run (process/). Resume it, without copying again?")
            resume_btn = box.addButton("Resume (keep the files)", QMessageBox.ButtonRole.AcceptRole)
            copy_btn = box.addButton("Copy again", QMessageBox.ButtonRole.DestructiveRole)
            box.addButton(QMessageBox.StandardButton.Cancel)
            box.setDefaultButton(resume_btn)
            box.exec()
            if box.clickedButton() is resume_btn:
                self._resume_photometry = True   # its plate solve resumed without asking again
                try:
                    self._copy_from_json_done(0)
                finally:
                    self._resume_photometry = False
                return
            if box.clickedButton() is not copy_btn:
                return
        else:
            reply = QMessageBox.question(
                self, "Load Dwarfium Session", msg,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Yes,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self._start_copy_from_json(
            lights, darks, bias_dir, flat_dir,
            bias_file=data.get("bias_file"),
            flat_file=data.get("flat_file"),
        )

    def _earlier_photometry_run(self, n_lights):
        """The working directory holds the lights of a session (at least
        n_lights) and as many green images in process/ - a photometry run to
        resume (_generate_photometry_script then offers the plate solve)."""
        cwd = self.current_working_directory
        lights_dir, proc = os.path.join(cwd, "lights"), os.path.join(cwd, "process")
        if not n_lights or not os.path.isdir(lights_dir) or not os.path.isdir(proc):
            return False
        fits_ext = (".fit", ".fits", ".fts")
        here = sum(1 for f in os.listdir(lights_dir) if f.lower().endswith(fits_ext))
        green = sum(1 for f in os.listdir(proc) if f.startswith("Green_") and f.lower().endswith(fits_ext))
        return here >= n_lights and green >= n_lights

    def _start_copy_from_json(self, lights, darks, bias_dir, flat_dir, bias_file=None, flat_file=None):
        """Copy lights, darks, bias and flat into Siril working directories."""
        cwd = self.current_working_directory
        self._release_working_dir()   # its folders are deleted below

        # Build (src, dest_dir) pairs
        pairs = []

        # Lights → lights/  (preserve panel subdirs for mosaics)
        lights_dir = os.path.join(cwd, "lights")
        if os.path.exists(lights_dir):
            file_cnt = sum(len(fs) for _, _, fs in os.walk(lights_dir))
            if file_cnt > 0:
                reply = self.ask(
                    "Delete existing lights?",
                    f"This will delete {file_cnt} file(s) in:\n{lights_dir}\nProceed?",
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return
                shutil.rmtree(lights_dir)
        os.makedirs(lights_dir, exist_ok=True)
        # Detect mosaic: files come from different parent directories
        parent_dirs = {os.path.basename(os.path.dirname(f)) for f in lights}
        is_mosaic = len(parent_dirs) > 1
        for f in lights:
            if is_mosaic:
                panel = os.path.basename(os.path.dirname(f))
                dest = os.path.join(lights_dir, panel)
            else:
                dest = lights_dir
            pairs.append((f, dest))
        # Darks → darks/
        darks_dir = os.path.join(cwd, "darks")
        shutil.rmtree(darks_dir, ignore_errors=True)
        if darks:
            os.makedirs(darks_dir, exist_ok=True)
            for f in darks:
                pairs.append((f, darks_dir))

        for old in ("biases", "flats", "flat"):
            shutil.rmtree(os.path.join(cwd, old), ignore_errors=True)

        # Bias → biases/  #update #20261106
        # DwarfLab factory: single PNG file; user-captured: subfolder with FITS/PNG
        bias_dest = os.path.join(cwd, "biases")
        if bias_file and os.path.isfile(bias_file):
            if os.path.exists(bias_dest): shutil.rmtree(bias_dest)
            os.makedirs(bias_dest, exist_ok=True)
            pairs.append((bias_file, bias_dest))
        elif bias_dir and os.path.isdir(bias_dir):
            if os.path.exists(bias_dest): shutil.rmtree(bias_dest)
            os.makedirs(bias_dest, exist_ok=True)
            for f in os.listdir(bias_dir):
                if f.lower().endswith((".fits", ".fit", ".fts", ".png")):
                    pairs.append((os.path.join(bias_dir, f), bias_dest))

        # Flat → flats/  #update #20261106
        flat_dest = os.path.join(cwd, "flats")
        if flat_file and os.path.isfile(flat_file):
            if os.path.exists(flat_dest): shutil.rmtree(flat_dest)
            os.makedirs(flat_dest, exist_ok=True)
            pairs.append((flat_file, flat_dest))
        elif flat_dir and os.path.isdir(flat_dir):
            if os.path.exists(flat_dest): shutil.rmtree(flat_dest)
            os.makedirs(flat_dest, exist_ok=True)
            for f in os.listdir(flat_dir):
                if f.lower().endswith((".fits", ".fit", ".fts", ".png")):
                    pairs.append((os.path.join(flat_dir, f), flat_dest))

        if not pairs:
            QMessageBox.information(self, "Nothing to copy", "No files to copy.")
            return

        # Delete process dir
        process_dir = os.path.join(cwd, "process")
        if os.path.exists(process_dir):
            self._release_working_dir()
            try:
                shutil.rmtree(process_dir)
            except OSError as e:
                QMessageBox.critical(
                    self, "process folder in use",
                    f"Could not delete {process_dir}:\n{e}\n\n"
                    "Close the image or sequence open in Siril (or a file open in another program) and try again.",
                )
                return

        self.progressbar.setMaximum(len(pairs))
        self.progressbar.setValue(0)
        self.progress_label.setText(f"0 / {len(pairs)}")

        self.json_btn.setDisabled(True)
        self.copy_btn.setDisabled(True)
        self.copyThread = CopyMultiThread(pairs=pairs)
        self.copyThread.progress.connect(self.progress_update)
        self.copyThread.done.connect(self._copy_from_json_done)
        self.copyThread.start()

    def _save_step(self, step: str):
        """Update the 'step' field in the loaded siril_megastack.json on disk.

        Called automatically after each major processing stage completes
        successfully, so the user can reload the JSON later and resume from
        where they left off without redoing earlier steps.

        Args:
            step: one of "copied", "stacked", "combined"
        """
        if not self._last_json_path or not self._last_megastack_data:
            return
        try:
            self._last_megastack_data["step"] = step
            with open(self._last_json_path, "w", encoding="utf-8") as f:
                json.dump(self._last_megastack_data, f, indent=2, ensure_ascii=False)
            self.siril.log(f"[step] JSON updated: step={step}", LogColor.BLUE)
        except Exception as e:
            self.siril.log(f"[step] Could not update JSON step: {e}", LogColor.SALMON)

    def _load_megastack_json(self, data: dict):
        """Handle a siril_megastack.json — multi-session, multi-filter."""
        self._last_megastack_data = data
        obj      = data.get("object", "Unknown")
        filters  = data.get("filters", [])
        single   = data.get("single_filter", True)
        hint     = data.get("combination_hint") or ("single" if single else "manual")
        all_groups = data.get("sessions_by_filter", {})
        clean_groups, skipped_restacked = separate_restacked(all_groups)
        groups, _origin = split_groups_by_geometry(clean_groups)
        cwd      = self.current_working_directory
        step     = data.get("step")  # None | "copied" | "stacked" | "combined"

        # Enable the mosaic builder button only if at least one RESTACKED_
        # session is present in the loaded data
        has_restacked = any(
            str(sess.get("session_name", "")).startswith("RESTACKED_")
            for sessions in all_groups.values()
            for sess in sessions
        )
        self.mosaic_btn.setDisabled(not has_restacked)

        # Adapt Copy/Build buttons based on how far processing has already gone
        # so the user can skip steps already done and resume from where they left off
        STEP_ORDER = [None, "copied", "stacked", "combined"]
        step_idx = STEP_ORDER.index(step) if step in STEP_ORDER else 0

        self.copy_btn.setDisabled(step_idx >= 1)           # already copied
        self.build_sessions_btn.setDisabled(step_idx >= 2) # already stacked
        # mosaic_btn state is managed separately (depends on RESTACKED presence)

        # Build summary
        step_label = f"  [step: {step}]" if step else "  [step: not started]"
        stack_mode = data.get("stack_mode", "raw")
        mode_label = (
            "  [mosaic panels: already-stacked FITS, no darks]"
            if stack_mode == "stacked_panels" else ""
        )
        lines = [f"Megastack — {obj}{step_label}{mode_label}", ""]
        total_lights = 0
        for flt, sessions in groups.items():
            n_lights = sum(len(s.get("lights", [])) for s in sessions)
            n_darks  = sum(s.get("darks", {}).get("count", 0) for s in sessions)
            total_lights += n_lights
            lines.append(f"  [{flt}]  {len(sessions)} session(s)  ·  {n_lights} lights  ·  {n_darks} darks")
        for flt, left_out in skipped_restacked.items():
            lines.append(f"  [{flt}]  {len(left_out)} RESTACKED_ session(s) NOT stacked with the normal ones "
                         "(never mixed)")
        lines += [
            "",
            f"Mode: {'single filter — simple Megastack' if single else f'multi-filter → {hint}'}",
            "",
            f"Siril home: {cwd}",
        ]
        if step:
            lines += [
                "",
                f"⚡ Already processed up to: {step}",
                "Buttons for completed steps are disabled.",
            ]
        else:
            lines += [
                "",
                "Lights will be copied to  lights_<filter>/",
                "Darks  will be copied to  darks_<filter>/",
            ]

        reply = QMessageBox.question(
            self, "Load Dwarfium Megastack", "\n".join(lines),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Yes,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        if step in ("copied", "stacked"):
            # Files already copied — just regenerate the scripts so
            # build_sessions_from_scripts has the lines it needs to resume
            # from the right step without recopying anything.
            cwd = self.current_working_directory
            self._last_generated_scripts = self._generate_megastack_scripts(data, cwd)
            # Only enable Build Sessions if there are scripts left to run
            self.build_sessions_btn.setDisabled(step == "stacked" and not any(
                os.path.basename(p).startswith("02_combine_")
                for p, _ in self._last_generated_scripts
            ))
        elif step == "combined":
            # Everything done — nothing left to run
            self._last_generated_scripts = []
            self.build_sessions_btn.setDisabled(True)
        else:
            # step is None — normal flow: copy files then generate scripts
            self._start_copy_megastack_json(data)

    def _start_copy_megastack_json(self, data: dict):
        """Copy lights and darks for each filter group, then generate .ssf scripts."""
        cwd    = self.current_working_directory
        self._release_working_dir()   # its folders are deleted below
        # One group per instrument inside a filter (see split_groups_by_geometry)
        groups, _origin = split_groups_by_geometry(separate_restacked(data.get("sessions_by_filter", {}))[0])
        single = data.get("single_filter", True)
        hint   = data.get("combination_hint") or ("single" if single else "manual")
        obj    = data.get("object", "Unknown").replace(" ", "_")

        pairs = []

        for flt, sessions in groups.items():
            flt_safe   = flt.replace(" ", "_").replace("/", "_")
            lights_dir = os.path.join(cwd, f"lights_{flt_safe}")
            darks_dir  = os.path.join(cwd, f"darks_{flt_safe}")

            # Clear and recreate
            if os.path.exists(lights_dir):
                shutil.rmtree(lights_dir)
            os.makedirs(lights_dir, exist_ok=True)

            # Decide, same as _generate_megastack_scripts, whether this
            # group's pipeline will be the "pre-stacked" one (no
            # calibrate/debayer) or the "raw" one (calibrate/debayer).
            # Every session already carries an accurate pre_stacked flag
            # (RESTACKED_ sessions always have it set to True), so this is
            # simply "does every session in the group already have no raw
            # lights left to calibrate". Do NOT filter RESTACKED_ out of
            # this check first — a group made up only of RESTACKED_
            # session(s) must count as fully pre-stacked too, otherwise it
            # gets wrongly treated as "mixed" and every session in it is
            # skipped.
            all_pre_stacked = bool(sessions) and all(
                s.get("pre_stacked") for s in sessions
            )

            # Lights — prefix with session index to avoid name collisions
            # (Dwarf sessions all contain 0000.fits, 0001.fits, ... and mosaic
            #  panels reuse the same names too)
            skipped_pre_stacked = []
            for s_idx, sess in enumerate(sessions, 1):
                sess_pre_stacked = bool(sess.get("pre_stacked")) or str(
                    sess.get("session_name", "")
                ).startswith("RESTACKED_")
                if sess_pre_stacked and not all_pre_stacked:
                    # This group will run the raw calibrate/-debayer
                    # pipeline (because at least one other session in the
                    # group still has raw lights). Copying an already
                    # fully-processed FITS (RESTACKED_ or
                    # stack_mode="stacked_panels") into that same folder
                    # would get it re-debayered/re-calibrated and corrupted.
                    # Skip it instead, and tell the user.
                    if sess.get("lights"):
                        skipped_pre_stacked.append(sess.get("session_name", ""))
                    continue
                for f in sess.get("lights", []):
                    # For mosaic panels keep the panel name in the prefix
                    parent = os.path.basename(os.path.dirname(f))
                    sess_name = os.path.basename(sess.get("session_dir", "") or "")
                    if parent and sess_name and parent != sess_name:
                        new_name = f"s{s_idx:02d}_{parent}_{os.path.basename(f)}"
                    else:
                        new_name = f"s{s_idx:02d}_{os.path.basename(f)}"
                    pairs.append((f, os.path.join(lights_dir, new_name)))

            if skipped_pre_stacked:
                self.siril.log(
                    f"[{flt}] WARNING: already-stacked session(s) "
                    f"{skipped_pre_stacked} were NOT included — this group "
                    "still has raw (non-stacked) sessions and would run the "
                    "calibrate/debayer pipeline, which would corrupt an "
                    "already-processed FITS. Run the already-stacked "
                    "session(s) as a separate Megastack (or restack the "
                    "others too) to combine everything together.",
                    LogColor.SALMON,
                )

            # Darks — deduplicate by source path (sessions often share the
            # same dark-library files); keep original names.
            # Also exclude RESTACKED_ sessions from dark aggregation — they
            # carry no lights and no relevant darks.
            all_darks, seen = [], set()
            for sess in sessions:
                if str(sess.get("session_name", "")).startswith("RESTACKED_"):
                    continue
                for f in sess.get("darks", {}).get("files", []):
                    if f not in seen:
                        seen.add(f)
                        all_darks.append(f)

            n_darks   = len(all_darks)
            has_darks = n_darks > 0

            # Warn if sessions in this group have different exposures —
            # a single master dark would not match all of them.
            # RESTACKED_ and other pre_stacked sessions are excluded:
            # they're already-stacked results (darks already applied, or
            # not needed for stack_mode="stacked_panels"), and contribute
            # no lights to calibrate against a master dark anyway.
            exposures = {
                s.get("exp_s")
                for s in sessions
                if s.get("exp_s") is not None
                and not s.get("pre_stacked")
                and not str(s.get("session_name", "")).startswith("RESTACKED_")
            }
            if len(exposures) > 1:
                self.siril.log(
                    f"[{flt}] WARNING: mixed exposures {sorted(exposures)}s — "
                    "darks may not match all sessions",
                    LogColor.SALMON,
                )

            if all_darks:
                if os.path.exists(darks_dir):
                    shutil.rmtree(darks_dir)
                os.makedirs(darks_dir, exist_ok=True)
                for f in all_darks:
                    pairs.append((f, darks_dir))

        if not pairs:
            QMessageBox.information(self, "Nothing to copy", "No files to copy.")
            return

        # Generate .ssf scripts
        self._last_generated_scripts = self._generate_megastack_scripts(data, cwd)

        # Copy files
        self.progressbar.setMaximum(len(pairs))
        self.progressbar.setValue(0)
        self.progress_label.setText(f"0 / {len(pairs)}")
        self.json_btn.setDisabled(True)
        self.copy_btn.setDisabled(True)
        self.copyThread = CopyMultiThread(pairs=pairs)
        self.copyThread.progress.connect(self.progress_update)
        self.copyThread.done.connect(self._copy_from_json_done)
        self.copyThread.start()

    def _generate_megastack_scripts(self, data: dict, cwd: str):
        """Generate one .ssf per filter group + one combination script if needed.

        Uses official Siril script syntax (validated against Siril 1.2+ docs):
          - convert <seqname> operates on current directory → cd into folder first
          - dual-band extraction: seqextract_HaOIII on calibrated CFA sequence (before debayer/stack)
          - rgbcomp uses positional args: rgbcomp red green blue -out=...
          - LRGB: rgbcomp -lum=image rgb_image -out=...
        """
        # RESTACKED_ sessions never mixed with normal ones of the same filter
        orig_groups, skipped_restacked = separate_restacked(data.get("sessions_by_filter", {}))
        for flt, left_out in skipped_restacked.items():
            self.siril.log(
                f"[{flt}] WARNING: RESTACKED_ session(s) {[s.get('session_name', '') for s in left_out]} "
                "are NOT stacked with the normal sessions of this filter (never mixed).",
                LogColor.SALMON,
            )
        # One stack per instrument inside a filter (a D3 and a Mini can't go in
        # one calibrate / register sequence): the stacks are merged first thing
        # in the combination script
        groups, origin = split_groups_by_geometry(orig_groups)
        for name in groups:
            if name not in orig_groups:
                self.siril.log(f"[{origin[name]}] split by instrument: {name} "
                               f"({len(groups[name])} session(s))", LogColor.BLUE)
        single = data.get("single_filter", True)
        hint   = data.get("combination_hint") or ("single" if single else "manual")
        obj    = data.get("object", "Unknown").replace(" ", "_")

        generated_scripts = []  # list of (ssf_path, lines) in execution order

        def _is_dualband(flt: str) -> bool:
            # Scope Archive names the filter "Duo-Band" (DwarfLab's own name),
            # "dual" elsewhere: with "dual" only, a Duo-Band group wasn't
            # recognised and the HaRGB combination took the first filter of
            # the JSON ("Astro") for the dual-band one - roles swapped
            return any(word in flt.lower() for word in ("dual", "duo"))

        # ── Per-filter stack scripts ──────────────────────────────────────────
        for flt, sessions in groups.items():
            flt_safe   = flt.replace(" ", "_").replace("/", "_")
            n_sessions = len(sessions)
            dualband   = _is_dualband(flt)

            # Exclude RESTACKED_ sessions from dark/light accounting — they
            # contribute no lights to calibrate and no relevant darks.
            normal_sessions = [
                s for s in sessions
                if not str(s.get("session_name", "")).startswith("RESTACKED_")
            ]
            # Count unique dark files across normal sessions
            dark_files_seen = set()
            for s in normal_sessions:
                for f in s.get("darks", {}).get("files", []):
                    dark_files_seen.add(f)
            n_darks   = len(dark_files_seen)
            has_darks = n_darks > 0

            # True when every session in this group is already fully
            # processed (calibrated + debayered + stacked) — e.g. mosaic
            # panels generated with stack_mode="stacked_panels",
            # RESTACKED_ sessions, or sessions from
            # generate_siril_megastack_json_manual. These must NOT be run
            # through calibrate/debayer again.
            # Checked across ALL sessions (not just normal_sessions): a
            # group made up entirely of RESTACKED_ session(s) must count as
            # fully pre-stacked too — excluding them here would make
            # `sessions` look empty/mixed and wrongly trigger the raw
            # pipeline (which then excludes them all with a warning).
            all_pre_stacked = bool(sessions) and all(
                s.get("pre_stacked") for s in sessions
            )
            mixed_pre_stacked = (
                not all_pre_stacked
                and any(s.get("pre_stacked") for s in sessions)
            )
            if mixed_pre_stacked:
                self.siril.log(
                    f"[{flt}] WARNING: mixes already-stacked sessions/panels with "
                    "raw ones — falling back to the raw pipeline for the whole "
                    "group. Consider running pre-stacked and raw sessions as "
                    "separate Megastacks.",
                    LogColor.SALMON,
                )

            proc = os.path.join(cwd, f"process_{flt_safe}")

            # True when the pre-stacked lights in this group actually come
            # from mosaic panels (different pointings covering a wider
            # field) rather than repeat sessions of the same framing —
            # these need astrometric mosaic alignment, not a plain
            # integration stack, or the result would be cropped down to
            # the overlap between panels instead of the full mosaic.
            has_mosaic_panels = any(s.get("is_mosaic") for s in sessions)

            if all_pre_stacked and dualband:
                # RESTACKED_ Duo-Band sessions are debayered RGB stacks: nothing
                # to extract from (seqextract_HaOIII needs a CFA sequence). They
                # are stacked as RGB, like any already-stacked group; Ha (R) and
                # OIII (mean of G and B) are taken from the result by the HaRGB
                # combination.
                self.siril.log(
                    f"[{flt}] already-stacked dual-band group: stacked as RGB, "
                    "Ha / OIII split at the combination step.",
                    LogColor.BLUE,
                )
                dualband = False

            if all_pre_stacked and not dualband and has_mosaic_panels:
                # Already-stacked mosaic panels: astrometric plate solving
                # + max-framing registration, same approach as
                # build_mosaic_from_restacked, so the final canvas covers
                # the full mosaic footprint instead of just the overlap
                # between panels. Requires Siril 1.4.0+.
                stack_line = (
                    f"stack r_light rej 3 3 -norm=addscale -maximize "
                    f"-overlap_norm -output_norm -rgb_equal"
                )
                if self.feather_checkbox.isChecked():
                    stack_line += f" -feather={self.feather_spinbox.value()}"
                stack_line += f" -out=../stack_{flt_safe}"

                lines = [
                    f"# Dwarfium Megastack — {obj} — filter: {flt}",
                    f"# {n_sessions} session(s) — already-stacked mosaic panels: "
                    "astrometric mosaic alignment (plate solve + max framing), "
                    "no calibrate/debayer",
                    "requires 1.4.0",
                    "setext fit",
                    f'cd "{cwd}"',
                    "",
                    "# Convert already-stacked panel FITS (no debayer needed)",
                    f"cd lights_{flt_safe}",
                    f"convert light -out=../process_{flt_safe}",
                    "cd ..",
                    "",
                    f"cd process_{flt_safe}",
                    "# Plate-solve each panel (local Gaia DR3 catalogue) then",
                    "# register with max framing so the canvas grows to fit",
                    "# every panel instead of shrinking to their overlap",
                    "seqplatesolve light -catalog=localgaia",
                    "seqapplyreg light -framing=max",
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(proc, 'light_*.fit')}",
                    "",
                    stack_line,
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(proc, 'r_light_*.fit')}",
                    "cd ..",
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'process_{flt_safe}')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'lights_{flt_safe}')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'darks_{flt_safe}')}",
                ]
                ssf_path = os.path.join(cwd, f"01_stack_{flt_safe}.ssf")
                with open(ssf_path, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines))
                self.siril.log(f"Script saved: {ssf_path}", LogColor.GREEN)
                generated_scripts.append((ssf_path, lines))
                continue

            if all_pre_stacked and not dualband and not has_mosaic_panels:
                # Already-stacked sessions of the same framing (not a
                # mosaic) — e.g. several nights each already stacked with
                # stack_mode="stacked_panels". A plain integration stack is
                # enough: just convert (no -debayer), register, and stack.
                # A single already-stacked file (a lone RESTACKED_ session of one
                # instrument - the groups are split per instrument): nothing to
                # register or stack, and Siril's register stops on a sequence of
                # one image. It is the stack, as it is.
                n_files = sum(len(s.get("lights", [])) for s in sessions)
                if n_files == 1:
                    lines = [
                        f"# Dwarfium Megastack — {obj} — filter: {flt}",
                        f"# {n_sessions} session(s) — a single already-stacked file: "
                        "used as the stack as it is (no register, no stack)",
                        "requires 1.2.0",
                        "setext fit",
                        f'cd "{cwd}"',
                        "",
                        "# Convert the already-stacked file (no debayer needed)",
                        f"cd lights_{flt_safe}",
                        f"convert light -out=../process_{flt_safe}",
                        "cd ..",
                        "",
                        f"cd process_{flt_safe}",
                        "load light_00001",
                        "cd ..",
                        f"save stack_{flt_safe}",
                        "",
                        f"# PYTHON_CLEANUP {os.path.join(cwd, f'process_{flt_safe}')}",
                        f"# PYTHON_CLEANUP {os.path.join(cwd, f'lights_{flt_safe}')}",
                        f"# PYTHON_CLEANUP {os.path.join(cwd, f'darks_{flt_safe}')}",
                    ]
                    ssf_path = os.path.join(cwd, f"01_stack_{flt_safe}.ssf")
                    with open(ssf_path, "w", encoding="utf-8") as f:
                        f.write("\n".join(lines))
                    self.siril.log(f"Script saved: {ssf_path}", LogColor.GREEN)
                    generated_scripts.append((ssf_path, lines))
                    continue
                lines = [
                    f"# Dwarfium Megastack — {obj} — filter: {flt}",
                    f"# {n_sessions} session(s) — already-stacked sessions: "
                    "convert + register + stack only (no calibrate/debayer)",
                    "requires 1.2.0",
                    "setext fit",
                    f'cd "{cwd}"',
                    "",
                    "# Convert already-stacked light frames (no debayer needed)",
                    f"cd lights_{flt_safe}",
                    f"convert light -out=../process_{flt_safe}",
                    "cd ..",
                    "",
                    f"cd process_{flt_safe}",
                    "register light",
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(proc, 'light_*.fit')}",
                    "",
                    f"stack r_light rej 3 3 -norm=addscale -out=../stack_{flt_safe}",
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(proc, 'r_light_*.fit')}",
                    "cd ..",
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'process_{flt_safe}')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'lights_{flt_safe}')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'darks_{flt_safe}')}",
                ]
                ssf_path = os.path.join(cwd, f"01_stack_{flt_safe}.ssf")
                with open(ssf_path, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines))
                self.siril.log(f"Script saved: {ssf_path}", LogColor.GREEN)
                generated_scripts.append((ssf_path, lines))
                continue

            lines = [
                f"# Dwarfium Megastack — {obj} — filter: {flt}",
                f"# {n_sessions} session(s) — generated by Dwarfium Scope Archive",
                "requires 1.2.0",
                "setext fit",
                f'cd "{cwd}"',
                "",
                "# Convert light frames",
                f"cd lights_{flt_safe}",
                f"convert light -out=../process_{flt_safe}",
                f"cd ..",
                "",
            ]
            if has_darks:
                if n_darks >= 2:
                    lines += [
                        "# Convert and stack darks into master dark",
                        f"cd darks_{flt_safe}",
                        f"convert dark -out=../process_{flt_safe}",
                        "cd ..",
                        "",
                    ]
                else:
                    # Single dark file — it's already a pre-stacked master
                    # (e.g. dark_exp_45..._stack_8.fits from DwarfLab).
                    # Convert it to a .fit so calibrate can reference it by
                    # the fixed name master_dark.
                    lines += [
                        "# Single pre-stacked dark — convert and save as master dark",
                        f"cd darks_{flt_safe}",
                        f"convert dark -out=../process_{flt_safe}",
                        "cd ..",
                        "",
                    ]
            lines += [
                f"cd process_{flt_safe}",
                "",
            ]
            if has_darks:
                if n_darks >= 2:
                    lines += [
                        "# Stack darks into master dark",
                        "stack dark rej 3 3 -nonorm -out=master_dark",
                        "",
                    ]
                else:
                    # Single dark already converted — load and save as master_dark
                    lines += [
                        "# Rename single dark to master_dark",
                        "load dark_00001",
                        "save master_dark",
                        "",
                    ]

            if dualband:
                # Dual-Band: calibrate WITHOUT debayer, extract Ha/OIII per frame, stack each
                seq = "pp_light" if has_darks else "light"
                proc = os.path.join(cwd, f"process_{flt_safe}")
                lines += [
                    "# Calibrate (keep CFA — no debayer before Ha/OIII extraction)",
                    "calibrate light -dark=master_dark -cc=dark -cfa" if has_darks
                        else "# (no darks — skipping calibration)",
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(proc, 'light_*.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(proc, 'dark_*.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(proc, 'master_dark.fit')}",
                    "",
                    "# Extract Ha and OIII from each calibrated frame (-resample=ha: without it",
                    "# the Ha is half the size of the OIII, and rgbcomp refuses the two together)",
                    f"seqextract_HaOIII {seq} -resample=ha",
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(proc, 'pp_light_*.fit')}",
                    "",
                    "# Register and stack the Ha sequence",
                    f"register Ha_{seq}",
                    f"stack r_Ha_{seq} rej 3 3 -norm=addscale -out=../stack_{flt_safe}_Ha",
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(proc, f'Ha_{seq}_*.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(proc, f'r_Ha_{seq}_*.fit')}",
                    "",
                    "# Register and stack the OIII sequence",
                    f"register OIII_{seq}",
                    f"stack r_OIII_{seq} rej 3 3 -norm=addscale -out=../stack_{flt_safe}_OIII",
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(proc, f'OIII_{seq}_*.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(proc, f'r_OIII_{seq}_*.fit')}",
                    "cd ..",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'process_{flt_safe}')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'lights_{flt_safe}')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'darks_{flt_safe}')}",
                ]
            else:
                # Broadband
                proc = os.path.join(cwd, f"process_{flt_safe}")
                if has_darks:
                    lines += [
                        "# Calibrate with master dark and debayer",
                        "calibrate light -dark=master_dark -cc=dark -cfa -equalize_cfa -debayer",
                        "",
                        f"# PYTHON_CLEANUP {os.path.join(proc, 'light_*.fit')}",
                        f"# PYTHON_CLEANUP {os.path.join(proc, 'dark_*.fit')}",
                        f"# PYTHON_CLEANUP {os.path.join(proc, 'master_dark.fit')}",
                        "",
                        "register pp_light",
                        "",
                        f"# PYTHON_CLEANUP {os.path.join(proc, 'pp_light_*.fit')}",
                        "",
                        f"stack r_pp_light rej 3 3 -norm=addscale -out=../stack_{flt_safe}",
                        "",
                        f"# PYTHON_CLEANUP {os.path.join(proc, 'r_pp_light_*.fit')}",
                    ]
                else:
                    # No darks: calibrate requires a master frame, so debayer
                    # must happen at conversion time instead. Rebuild sequence.
                    lines = [
                        f"# Dwarfium Megastack — {obj} — filter: {flt}",
                        f"# {n_sessions} session(s) — no darks: debayer at convert",
                        "requires 1.2.0",
                        "setext fit",
                        f'cd "{cwd}"',
                        "",
                        f"cd lights_{flt_safe}",
                        f"convert light -debayer -out=../process_{flt_safe}",
                        "cd ..",
                        "",
                        f"cd process_{flt_safe}",
                        "register light",
                        "",
                        f"# PYTHON_CLEANUP {os.path.join(proc, 'light_*.fit')}",
                        "",
                        f"stack r_light rej 3 3 -norm=addscale -out=../stack_{flt_safe}",
                        "",
                        f"# PYTHON_CLEANUP {os.path.join(proc, 'r_light_*.fit')}",
                    ]
                lines.append("cd ..")
                lines += [
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'process_{flt_safe}')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'lights_{flt_safe}')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, f'darks_{flt_safe}')}",
                ]

            ssf_path = os.path.join(cwd, f"01_stack_{flt_safe}.ssf")
            with open(ssf_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            self.siril.log(f"Script saved: {ssf_path}", LogColor.GREEN)
            generated_scripts.append((ssf_path, lines))

        # ── Merge the per-instrument stacks of each filter ────────────────────
        # (stack_<filter> from stack_<filter>_<Dwarf>..., astrometric alignment:
        # the instruments have different plate scales). The combination below
        # then works on the original filters, as before.
        def _safe(name):
            return name.replace(" ", "_").replace("/", "_")

        def _merge(items, out_name, rgb, tag):
            """items: [(stack name, its sessions)]. The first image of the
            sequence is the registration reference, so the coarsest plate scale
            goes first (the others are brought to it, as a D3 scaled down to the
            Mini's): the merged stacks of every filter then share a scale."""
            if len(items) == 1:     # nothing to align: just the name the combination expects
                return [f'cd "{cwd}"', f"load {items[0][0]}", f"save {out_name}", ""]

            def _scale(item):
                geo = session_geometry(item[1][0]) if item[1] else None
                return -(geo[2] if geo and geo[2] else 0.0)
            items = sorted(items, key=_scale)
            tmp = os.path.join(cwd, f"merge_tmp_{tag}")
            if os.path.isdir(tmp):
                shutil.rmtree(tmp)
            os.makedirs(tmp, exist_ok=True)
            out = [f'cd "{cwd}"']
            for i, (name, sessions) in enumerate(items, 1):
                # Each stack solved alone, with its own focal length / pixel size
                out += [f"load {name}",
                        "platesolve " + " ".join(platesolve_args(sessions)),
                        f'save "merge_tmp_{tag}/img_{i}"']
            stack = "stack r_merge_ rej 3 3 -norm=addscale -maximize -overlap_norm -output_norm"
            if rgb:
                stack += " -rgb_equal"
            # "Feather edges" ticked: the footprint of the smaller instrument no longer
            # shows as a rectangle in the merged stack (user's M 42, Dec 2026)
            if self.feather_checkbox.isChecked():
                stack += f" -feather={self.feather_spinbox.value()}"
            out += [f"cd merge_tmp_{tag}", "link merge_",
                    "seqplatesolve merge_ -catalog=localgaia",
                    "seqapplyreg merge_ -framing=max",
                    stack + f" -out=../{out_name}",
                    "cd ..",
                    f"# PYTHON_CLEANUP {tmp}", ""]
            return out

        def _extracted(sub):
            return any("seqextract_HaOIII" in "\n".join(l) for p, l in generated_scripts
                       if os.path.basename(p) == f"01_stack_{_safe(sub)}.ssf")

        merge_lines = []
        for flt in orig_groups:
            subs = [k for k in groups if origin[k] == flt]
            if len(subs) < 2:
                continue
            flt_safe = _safe(flt)
            extracted = [k for k in subs if _extracted(k)] if _is_dualband(flt) else []
            plain = [k for k in subs if k not in extracted]
            if extracted and plain:
                # a dual-band filter split between CFA stacks (Ha / OIII extracted) and RGB stacks
                keep_extracted = len(extracted) >= len(plain)
                self.siril.log(
                    f"[{flt}] WARNING: some instruments' stacks are Ha / OIII extracted, others RGB - "
                    f"only the {'extracted' if keep_extracted else 'RGB'} ones are merged.", LogColor.SALMON)
                extracted, plain = (extracted, []) if keep_extracted else ([], plain)
            merge_lines += [f"# Merge the {flt} stacks of the different instruments: "
                            + ", ".join(subs)]
            if extracted:
                merge_lines += _merge([(f"stack_{_safe(k)}_Ha", groups[k]) for k in extracted], f"stack_{flt_safe}_Ha", False, f"{flt_safe}_Ha")
                merge_lines += _merge([(f"stack_{_safe(k)}_OIII", groups[k]) for k in extracted], f"stack_{flt_safe}_OIII", False, f"{flt_safe}_OIII")
            else:
                merge_lines += _merge([(f"stack_{_safe(k)}", groups[k]) for k in plain], f"stack_{flt_safe}", True, flt_safe)
        if merge_lines:
            merge_lines = ["requires 1.4.0", ""] + merge_lines

        # The combination works on the original filters
        groups = orig_groups

        # ── Combination script ────────────────────────────────────────────────
        if not single and hint not in ("single", "manual"):
            filter_keys = list(groups.keys())
            lines = [
                f"# Dwarfium Megastack — {obj} — combination: {hint}",
                "# Run AFTER all 01_stack_*.ssf scripts",
                "requires 1.2.0",
                f'cd "{cwd}"',
                "",
            ] + merge_lines

            if hint == "HaRGB":
                dual  = next((k for k in filter_keys if _is_dualband(k)), filter_keys[0])
                astro = next((k for k in filter_keys if k != dual), filter_keys[-1])
                d_safe = dual.replace(" ", "_").replace("/", "_")
                a_safe = astro.replace(" ", "_").replace("/", "_")
                # Detect whether the Duo-Band stack script used seqextract_HaOIII
                # (producing stack_Duo-Band_Ha + _OIII mono files) or a normal
                # debayer pipeline (producing a single stack_Duo-Band.fit RGB).
                # Check the already-generated 01_stack script lines for this filter.
                dual_was_extracted = any(
                    "seqextract_HaOIII" in "\n".join(l)
                    for p, l in generated_scripts
                    if d_safe in os.path.basename(p)
                )
                single_dwarf = data.get("single_dwarf", True)

                # ── Decide alignment strategy ─────────────────────────────
                # Use per-session RA/DEC if available to detect significant
                # field offsets (different pointings), which need astrometric
                # alignment regardless of whether it's the same Dwarf.
                # Fallback: use single_dwarf flag only.
                def _mean_radec(sessions):
                    ras  = [s["ra"]  for s in sessions if s.get("ra")  is not None]
                    decs = [s["dec"] for s in sessions if s.get("dec") is not None]
                    return (sum(ras)/len(ras)  if ras  else None,
                            sum(decs)/len(decs) if decs else None)

                ra_a, dec_a = _mean_radec(groups.get(astro, []))
                ra_d, dec_d = _mean_radec(groups.get(dual,  []))
                if ra_a is not None and ra_d is not None:
                    delta_ra  = abs(ra_a  - ra_d)
                    delta_dec = abs(dec_a - dec_d)
                    # > 0.5° offset → fields differ enough to need plate solving
                    needs_platesolve = delta_ra > 0.5 or delta_dec > 0.5
                else:
                    # No per-session coords — fall back to Dwarf comparison
                    needs_platesolve = not single_dwarf
                # Image size / plate scale of the two groups, read in their
                # lights: a different scale (Mini against D3) needs the
                # astrometric registration even when the pointings are alike;
                # the same geometry (the same Dwarf, two filters) keeps the
                # fast star registration. Unknown: the test above stands.
                same_geo = same_geometry(list(groups.get(astro, [])) + list(groups.get(dual, [])))
                if same_geo is False:
                    needs_platesolve = True
                self.siril.log(
                    f"[HaRGB] alignment: {'astrometric (plate solve)' if needs_platesolve else 'star registration'}"
                    f" - same geometry: {same_geo}, single_dwarf: {single_dwarf}",
                    LogColor.BLUE,
                )

                # ── Alignment step ────────────────────────────────────────
                # The stacks (broadband colour, Ha, OIII) must be aligned
                # before combining.
                # - same geometry (same Dwarf, two filters) → star-based
                #   registration, fast
                # - other scale / field → astrometric plate solving, handles
                #   different pixel scales / fields of view
                # Three images: broadband, Ha, OIII. With a Duo-Band RGB stack
                # (no extraction) the Ha is its R channel and the OIII the mean
                # of its G and B channels.
                ha_gain   = round(self.ha_blend_spinbox.value(), 2)
                oiii_g    = round(self.oiii_g_spinbox.value(), 2)
                oiii_b    = round(self.oiii_b_spinbox.value(), 2)
                starless  = self.starless_checkbox.isChecked()
                subsky    = self.subsky_checkbox.isChecked()
                SUB = ['subsky 1'] if subsky else []
                ha_stack  = f"stack_{d_safe}_Ha" if dual_was_extracted else f"stack_{d_safe}"
                oiii_stack = f"stack_{d_safe}_OIII" if dual_was_extracted else None
                lines += [
                    f"# ── Align {a_safe} and {d_safe} stacks before combining ──",
                ]
                # Create the alignment sub-folder now (at script generation time,
                # in Python) so it exists before any Siril command runs.
                # Wipe it first: if a previous attempt for this object failed
                # or was interrupted before its "# PYTHON_CLEANUP align_tmp"
                # ran, stale FITS files left over from that run would get
                # swept into "link align_" alongside img_1/img_2/img_3, producing
                # a sequence with more frames than expected and breaking
                # "register align_" (file-not-found on align_0000N.fit).
                align_tmp = os.path.join(cwd, "align_tmp")
                if os.path.isdir(align_tmp):
                    shutil.rmtree(align_tmp)
                os.makedirs(align_tmp, exist_ok=True)

                if needs_platesolve:
                    lines += [
                        "# Other scale / field offset > 0.5° — astrometric registration (requires Gaia local)",
                        "requires 1.4.0",
                    ]
                else:
                    lines += [
                        "# Same Dwarf / same geometry — star-based registration (fast, no catalogue needed)",
                    ]
                lines += [
                    "# Work in a dedicated sub-folder so link/convert only sees these images",
                    f'cd "{cwd}"',
                ]
                # Plate solve: each image alone first (seqplatesolve would apply the
                # first image's focal length / pixel size to all of them); only the
                # pointing is given, the merged stacks' headers hold their own optics
                def _solve(sessions):
                    if not needs_platesolve:
                        return []
                    return ["platesolve " + " ".join(platesolve_args(sessions, optics=False))]
                lines += [f"load stack_{a_safe}"] + _solve(groups.get(astro, [])) + ['save "align_tmp/img_1"']
                if oiii_stack:
                    # The extracted Ha and OIII are mono, the broadband has 3 layers:
                    # register stops on a sequence that mixes them ("number of layers
                    # (1) is not consistent with sequence (3)"). Each one goes in with
                    # its layer repeated 3 times, a single layer is taken back below.
                    lines += [
                        "# Ha and OIII as 3-layer images, like the broadband (same sequence)",
                        f"rgbcomp {ha_stack} {ha_stack} {ha_stack} -out=mono3_ha",
                        f"rgbcomp {oiii_stack} {oiii_stack} {oiii_stack} -out=mono3_oiii",
                        "load mono3_ha",
                    ] + _solve(groups.get(dual, [])) + ['save "align_tmp/img_2"', "load mono3_oiii"]
                    lines += _solve(groups.get(dual, [])) + ['save "align_tmp/img_3"']
                else:
                    lines += [f"load {ha_stack}"] + _solve(groups.get(dual, [])) + ['save "align_tmp/img_2"']
                lines += ["cd align_tmp", "link align_"]
                if needs_platesolve:
                    # -framing=current: every image on the frame of the reference
                    # (the broadband), so they all have the same size - pm refuses
                    # images of other dimensions (with max, 2685x1540 against
                    # 2670x1515 in the user's M 42 log, Dec 2026). The merge of the
                    # stacks above stays on max: stack takes any size.
                    lines += [
                        "seqplatesolve align_ -catalog=localgaia",
                        "seqapplyreg align_ -framing=current",
                    ]
                else:
                    lines += [
                        "register align_",
                        "seqapplyreg align_",
                    ]
                lines += [
                    "",
                    f"# r_align_00001 = {a_safe}, r_align_00002 = {d_safe}"
                    + (" Ha, r_align_00003 = OIII" if oiii_stack else " (RGB)"),
                    "# Broadband colour image. DwarfLab stacks have a coloured sky (light pollution:",
                    "# R well above G and B): a linked stretch keeps it and the whole image comes",
                    "# out red (user's M 42, Dec 2026). Each channel is stretched on its own: the",
                    "# sky comes out neutral. A colour calibration (SPCC / PCC) of the broadband",
                    "# stack remains better for the colours of the objects.",
                    "load r_align_00001",
                ] + SUB + [
                    'save "astro_lin"',
                    "autostretch",
                    'save "astro_c"',
                    "",
                ]
                if oiii_stack:
                    lines += [
                        "# Aligned Duo-Band Ha and OIII: back to mono (their 3 layers are the same)",
                        "load r_align_00002",
                        "split mono_ha mono_ha_2 mono_ha_3",
                        "load mono_ha",
                    ] + SUB + [
                        'save "aligned_ha"',
                        "load r_align_00003",
                        "split mono_oiii mono_oiii_2 mono_oiii_3",
                        "load mono_oiii",
                    ] + SUB + [
                        'save "aligned_oiii"',
                        f'cd "{cwd}"',
                        "",
                    ]
                else:
                    lines += [
                        "# Split aligned Duo-Band RGB: Ha = R channel, OIII = mean of G and B",
                        "load r_align_00002",
                        "split duoband_ha duoband_g duoband_b",
                        "load duoband_ha",
                    ] + SUB + [
                        'save "aligned_ha"',
                        f'cd "{cwd}"',
                        'pm "($align_tmp/duoband_g$ + $align_tmp/duoband_b$) / 2"',
                    ] + SUB + [
                        'save "align_tmp/aligned_oiii"',
                        "",
                    ]
                lines += [
                    "# Each narrowband channel stretched on its own (mono)",
                    "load align_tmp/aligned_ha",
                    "autostretch",
                    'save "align_tmp/ha_s"',
                    "load align_tmp/aligned_oiii",
                    "autostretch",
                    'save "align_tmp/oiii_s"',
                    "",
                ]
                if starless:
                    lines += [
                        "# Ha without its stars too: the blend goes into the starless broadband,",
                        "# the Ha stars would add red stars on top of the ones put back at the end",
                        "load align_tmp/ha_s",
                        "save ha_s_c",
                        "load ha_s_c",
                        "starnet -nostarmask",
                        "load starless_ha_s_c",
                        'save "align_tmp/ha_s"',
                        "",
                    ]
                if starless:
                    lines += [
                        "# Stars apart (StarNet, set up in Siril's preferences): the narrowband is",
                        "# blended into the starless broadband, the stars put back at the end.",
                        "load align_tmp/astro_c",
                        "save astro_c",
                        "load astro_c",
                        "starnet",
                        "load starless_astro_c",
                        "split sl_r sl_g sl_b",
                        "",
                    ]
                else:
                    lines += [
                        "load align_tmp/astro_c",
                        "split sl_r sl_g sl_b",
                        "",
                    ]
                lines += [
                    "# HaRGB blend on the stretched images:",
                    f"#   R = max(Astro_R, Ha × {ha_gain})",
                    f"#   G = Astro_G + OIII × {oiii_g}",
                    f"#   B = Astro_B + OIII × {oiii_b}",
                    f'pm "max($sl_r$, $align_tmp/ha_s$ * {ha_gain})"',
                    "save blend_r",
                    f'pm "min(1, $sl_g$ + $align_tmp/oiii_s$ * {oiii_g})"',
                    "save blend_g",
                    f'pm "min(1, $sl_b$ + $align_tmp/oiii_s$ * {oiii_b})"',
                    "save blend_b",
                    "",
                    "rgbcomp blend_r blend_g blend_b",
                    "# rgbcomp always outputs 'composed_rgb'",
                    "load composed_rgb",
                ]
                if starless:
                    lines += [
                        "# Stars back with a screen blend: 1 - (1 - image) × (1 - stars)",
                        'pm "1 - (1 - $composed_rgb$) * (1 - $starmask_astro_c$)"',
                    ]
                lines += [
                    f"save final_{obj}_HaRGB",
                    "",
                    "# ── Linear version (not stretched): to process further in Siril ──",
                    "# Same blend as above, on the linear images. The Ha and the OIII are first",
                    "# matched to the broadband channel they are added to (linear_match: scale and",
                    "# offset), as their levels are not the same. No star separation here, no",
                    "# colour calibration: the sky is as coloured as in the stack (SPCC / PCC,",
                    "# background extraction and stretch are for you to do).",
                    "load align_tmp/astro_lin",
                    "split lin_r lin_g lin_b",
                    "load align_tmp/aligned_ha",
                    "linear_match lin_r 0 0.92",
                    'save "align_tmp/ha_lin_m"',
                    "load align_tmp/aligned_oiii",
                    "linear_match lin_g 0 0.92",
                    'save "align_tmp/oiii_lin_m"',
                    f'pm "max($lin_r$, $align_tmp/ha_lin_m$ * {ha_gain})"',
                    "save blend_lr",
                    f'pm "$lin_g$ + $align_tmp/oiii_lin_m$ * {oiii_g}"',
                    "save blend_lg",
                    f'pm "$lin_b$ + $align_tmp/oiii_lin_m$ * {oiii_b}"',
                    "save blend_lb",
                    "rgbcomp blend_lr blend_lg blend_lb",
                    "load composed_rgb",
                    f"save final_{obj}_HaRGB_linear",
                    "",
                    "# Cleanup intermediate files — keep only stack_*.fit and final_*.fit",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'align_tmp')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'mono3_*.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'composed_rgb.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'blend_*.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'lin_*.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'sl_*.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'astro_c.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'starless_astro_c.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'ha_s_c.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'starless_ha_s_c.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'starmask_astro_c.fit')}",
                    "",
                    # The images are already stretched (autostretch above): no
                    # second autostretch before the JPEG
                    f"load final_{obj}_HaRGB",
                    f"savejpg final_{obj}_HaRGB 95",
                ]

            elif hint == "HOO_stars":
                dual = next((k for k in filter_keys if _is_dualband(k)), filter_keys[0])
                uvir = next((k for k in filter_keys if k != dual), filter_keys[-1])
                d_safe = dual.replace(" ", "_").replace("/", "_")
                u_safe = uvir.replace(" ", "_").replace("/", "_")
                lines += [
                    f"# HOO: R = Ha, G = OIII, B = OIII (both mono, from 01_stack_{d_safe}.ssf)",
                    f"rgbcomp stack_{d_safe}_Ha stack_{d_safe}_OIII stack_{d_safe}_OIII",
                    f"load composed_rgb",
                    f"save final_{obj}_HOO",
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'composed_rgb.fit')}",
                    "",
                    f"load final_{obj}_HOO",
                    "autostretch",
                    f"savejpg final_{obj}_HOO 95",
                    "",
                    f"# Optional star blend: stack_{u_safe} (UV/IR Cut) has natural star colors.",
                    f"# In Siril GUI use PixelMath, e.g.:  $final_{obj}_HOO$ * 0.85 + $stack_{u_safe}$ * 0.15",
                    f"# Or use StarNet to extract stars from stack_{u_safe} and screen-blend them.",
                ]

            elif hint == "RGB_combine":
                # Astro LP (color) + UV/IR Cut (color) → use UV/IR luminance via its green channel
                astro = next((k for k in filter_keys if "astro" in k.lower()), filter_keys[0])
                uvir  = next((k for k in filter_keys if k != astro), filter_keys[-1])
                a_safe = astro.replace(" ", "_").replace("/", "_")
                u_safe = uvir.replace(" ", "_").replace("/", "_")
                lines += [
                    f"# Extract a luminance from the UV/IR Cut stack (green channel ≈ luminance)",
                    f"load stack_{u_safe}",
                    f"split uvir_r uvir_g uvir_b",
                    "",
                    f"# LRGB: luminance from UV/IR Cut applied to the Astro color stack",
                    f"rgbcomp -lum=uvir_g stack_{a_safe}",
                    f"load composed_rgb",
                    f"save final_{obj}_LRGB",
                    "",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'composed_rgb.fit')}",
                    f"# PYTHON_CLEANUP {os.path.join(cwd, 'uvir_g.fit')}",
                    "",
                    f"load final_{obj}_LRGB",
                    "autostretch",
                    f"savejpg final_{obj}_LRGB 95",
                ]

            ssf_path = os.path.join(cwd, f"02_combine_{hint}.ssf")
            with open(ssf_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            self.siril.log(f"Combination script saved: {ssf_path}", LogColor.GREEN)
            generated_scripts.append((ssf_path, lines))

        elif merge_lines:
            # One filter (or a manual combination) but several instruments:
            # their stacks still have to be merged
            lines = [
                f"# Dwarfium Megastack — {obj} — merge of the per-instrument stacks",
                "# Run AFTER all 01_stack_*.ssf scripts",
                f'cd "{cwd}"',
                "",
            ] + merge_lines
            ssf_path = os.path.join(cwd, "02_combine_merge.ssf")
            with open(ssf_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            self.siril.log(f"Merge script saved: {ssf_path}", LogColor.GREEN)
            generated_scripts.append((ssf_path, lines))
            if hint == "manual":
                self.siril.log(
                    "Manual combination — run the stack scripts, the merge script, then combine "
                    "the stacked files in Siril GUI.", LogColor.SALMON)

        elif hint == "manual":
            self.siril.log(
                "Manual combination — run the stack scripts then combine the stacked files in Siril GUI.",
                LogColor.SALMON,
            )

        return generated_scripts

    def build_sessions_from_scripts(self):
        """Run the generated 01_stack_*.ssf (and 02_combine_*.ssf, if any)
        scripts directly in this Siril session, reusing the exact same lines
        that were written to disk by _generate_megastack_scripts — so this
        always stays in sync with whatever script logic produces.
        """
        scripts = self._last_generated_scripts
        if not scripts:
            QMessageBox.warning(
                self, "No scripts available",
                "Load a Dwarfium JSON and copy files first to generate the scripts."
            )
            return

        # Filter out already-completed scripts based on current step
        current_step = (self._last_megastack_data or {}).get("step")
        if current_step == "stacked":
            # Stacks done — only run the combination script if present
            scripts_to_run = [(p, l) for p, l in scripts
                              if os.path.basename(p).startswith("02_combine_")]
            if not scripts_to_run:
                QMessageBox.information(self, "Nothing to do",
                    "Stacks already done and no combination script to run.")
                return
        else:
            scripts_to_run = scripts

        reply = QMessageBox.question(
            self, "Build Sessions",
            f"This will run {len(scripts_to_run)} script(s) directly in this Siril session:\n\n"
            + "\n".join(os.path.basename(p) for p, _ in scripts_to_run)
            + "\n\nProceed?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Yes,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self.build_sessions_btn.setDisabled(True)
        self.json_btn.setDisabled(True)
        self.copy_btn.setDisabled(True)
        self.mosaic_btn.setDisabled(True)

        ran_ok = True
        self._build_log_path = os.path.join(self.current_working_directory, "build_sessions.log")
        self._build_log(f"=== Build Sessions {datetime.now():%Y-%m-%d %H:%M:%S}: "
                        + ", ".join(os.path.basename(p) for p, _ in scripts_to_run), new=True)

        def _progress(done, total, step=""):
            self.progressbar.setMaximum(max(total, 1))
            self.progressbar.setValue(done)
            self.progress_label.setText(f"{done} / {total}")

        runner = ScriptRunner(self.siril, self.current_working_directory, self._build_log, progress=_progress,
                              idle=QApplication.processEvents, run_cmd=self._siril_cmd,
                              log_path=self._build_log_path)
        for ssf_path, lines in scripts_to_run:
            ssf_name = os.path.basename(ssf_path)
            # The script as it is on disk: a line changed by hand counts
            # (user-reported Oct 2026: a findcompstars line commented out in
            # the .ssf was run all the same - the lines of the load were)
            try:
                with open(ssf_path, encoding="utf-8") as script_file:
                    lines = script_file.read().splitlines()
            except OSError:
                pass
            self.siril.log(f"[build] Running {ssf_name}…", LogColor.BLUE)
            ran_ok = runner.run_script(ssf_path, lines)
            if not ran_ok:
                break
            # Update step after each script completes successfully
            if ssf_name.startswith("01_stack_"):
                self._save_step("stacked")
            elif ssf_name.startswith("02_combine_"):
                self._save_step("combined")

        if not ran_ok:
            # A script stopped before its own "cd ..": Siril back to the working directory
            self._release_working_dir()
        self.build_sessions_btn.setDisabled(False)
        self.json_btn.setDisabled(False)
        self.copy_btn.setDisabled(False)
        self.mosaic_btn.setDisabled(not bool(self._last_megastack_data))

        if ran_ok:
            self.siril.log("[build] All scripts completed successfully.", LogColor.GREEN)
            summary = runner.summary
            QMessageBox.information(self, "Build complete", "All scripts ran successfully."
                                    + ("\n\n" + "\n".join(summary) if summary else ""))
        else:
            failed, why = runner.error or ("", "")
            QMessageBox.critical(
                self, "Build failed",
                (f"Failed in {ssf_name}:\n{failed}\n\nError: {str(why) or type(why).__name__}" if failed
                 else f"{ssf_name} did not finish.")
                + f"\n\nDetails in Siril's log and in:\n{self._build_log_path}"
            )

    def _build_log(self, text, new=False):
        """One line in build_sessions.log (Siril working directory), written
        and flushed before each command (user-reported Oct 2026: Siril closed
        on a 141-image session, its log gone with it): the last line is where
        it stopped."""
        path = getattr(self, "_build_log_path", None) or os.path.join(self.current_working_directory, "build_sessions.log")
        try:
            with open(path, "w" if new else "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%H:%M:%S} {text}\n")
                f.flush()
                os.fsync(f.fileno())
        except OSError:
            pass

    def _siril_cmd(self, *args):
        """self.siril.cmd(*args) in a background thread, this window kept alive
        meanwhile - the command and its elapsed time shown (user-reported Oct
        2026: on 509 images, calibrate ran for minutes with the window frozen,
        Windows calling it not responding, it looked crashed). Raises the
        command's error."""
        import threading
        import time
        outcome = {}

        def _run():
            try:
                self.siril.cmd(*args)
            except BaseException as e:   # given back to the caller
                outcome["error"] = e

        worker = threading.Thread(target=_run, daemon=True)
        start = time.monotonic()
        maximum, value = self.progressbar.maximum(), self.progressbar.value()
        worker.start()
        worker.join(0.3)
        if worker.is_alive():   # a long one: a busy bar and the time
            self.progressbar.setMaximum(0)
            while worker.is_alive():
                elapsed = int(time.monotonic() - start)
                self.progress_label.setText(f"{args[0]}: {elapsed // 60} min {elapsed % 60:02d} s"
                                            if elapsed >= 60 else f"{args[0]}: {elapsed} s")
                QApplication.processEvents()
                worker.join(0.1)
            self.progressbar.setMaximum(maximum)
            self.progressbar.setValue(value)
            elapsed = int(time.monotonic() - start)
            if elapsed >= 30:
                self._build_log(f"  ({args[0]}: {elapsed // 60} min {elapsed % 60:02d} s)")
        if "error" in outcome:
            raise outcome["error"]

    def _release_working_dir(self):
        """Siril out of its subfolders, its image / sequence closed, so that
        process/ can be deleted (user-reported Oct 2026, Windows: a script
        stopped on a failed command left Siril in process/ with its sequence
        open, and the next copy failed on os.rmdir)."""
        cwd = self.current_working_directory
        for args in (("close",), ("cd", f'"{cwd}"' if " " in cwd else cwd)):
            try:
                self.siril.cmd(*args)
            except s.SirilError:
                pass

    def _copy_from_json_done(self, count):
        """Called when JSON-based copy is complete."""
        photometry = None
        # _last_session_data: None after a megastack JSON
        if self.photometry_checkbox.isChecked() and self._last_session_data:
            photometry = self._generate_photometry_script(self._last_session_data, self.current_working_directory)
            if photometry:
                self._last_generated_scripts = [photometry]
        self.json_btn.setDisabled(False)
        self.copy_btn.setDisabled(False)
        self.build_sessions_btn.setDisabled(not self._last_generated_scripts)
        self.progressbar.setValue(0)
        self._save_step("copied")
        self.progressbar.setMaximum(1)
        self.progress_label.setText("completed")
        self.siril.log(f"Dwarfium JSON copy complete: {count} file(s) copied.", LogColor.GREEN)
        if photometry:
            QMessageBox.information(
                self,
                "Copy complete",
                f"{count} file(s) copied to Siril working directory.\n"
                f"Photometry script generated: {os.path.basename(photometry[0])}\n"
                f"Click Build Sessions to run it (the light curve is written in the\n"
                f"process folder: light_curve_*.csv).",
            )
            return
        QMessageBox.information(
            self,
            "Copy complete",
            f"{count} file(s) copied to Siril working directory.\n"
            f"You can now close this window and run your Siril script.",
        )

    def check_exposure(self):
        """Measures the variable star in a few test frames (the "🔆 Check
        exposure" button) - user-requested Oct 2026: set the exposure and gain
        of a photometry session from a few test frames. Each frame: green
        channel (as the photometry script), plate solve, the star and its
        comparison stars from findcompstars, Siril's PSF of the stars found.
        Reports the star's peak against the 12-bit saturation level, its S/N,
        the comparison stars saturated, the longest exposure at that gain
        (the signal is proportional to the exposure), the S/N at the faintest
        for its amplitude (VSX's by default) and the Moon."""
        files, _ = QFileDialog.getOpenFileNames(
            self, "Test frames of the variable star", "",
            "FITS files (*.fits *.fit *.fts);;All files (*.*)",
        )
        if not files:
            return
        # astropy reads the plate solved images (measure_star)
        s.ensure_installed(["astropy"])
        first = {key: value for _, key, value, _ in read_fits_cards(files[0])}
        star, ok = QInputDialog.getText(
            self, "Check exposure",
            "Variable star (name known to Siril / SIMBAD, e.g. RZ Cas):",
            text=(first.get("OBJECT") or "").strip(),
        )
        star = " ".join(star.split())
        if not ok or not star:
            return
        # Its amplitude from VSX when known (an eclipse depth or a pulsation's range)
        vsx_errors = []
        vsx = vsx_star(star, errors=vsx_errors)
        # Frames without a target (RA = DEC = 0): the plate solve starts at the star's
        self._check_center = (vsx["ra"], vsx["dec"]) if vsx and vsx.get("ra") is not None \
            and vsx.get("dec") is not None else None
        if vsx_errors:
            self.siril.log(f"[check exposure] VSX: {star}: {vsx_errors[0]}", LogColor.SALMON)
        default = round(vsx["amplitude"], 2) if vsx and vsx["amplitude"] else 1.0
        known = (f"VSX: {vsx['type']}, {vsx['max']:g} - {vsx['min']:g} mag\n" if vsx and vsx["amplitude"]
                 and vsx["max"] is not None and vsx["min"] is not None else
                 (f"VSX: {vsx['type']}\n" if vsx else f"Not found in VSX ({(vsx_errors or ['?'])[0]})\n"))
        depth, ok = QInputDialog.getDouble(
            self, "Check exposure",
            known + "Amplitude (mag) - eclipse depth or range of the variation - for the S/N at the faintest:",
            default, 0.0, 5.0, 2,
        )
        if not ok:
            return

        work = os.path.join(self.current_working_directory, "exposure_check")
        os.makedirs(work, exist_ok=True)
        margin_level = 0.8 * _DWARF_12BIT_PHOT_MAX
        kind = f" ({vsx['type']})" if vsx and vsx.get("type") else ""
        report = [f"Exposure check — {star}{kind} — amplitude {depth:.2f} mag",
                  f"Saturation level {_DWARF_12BIT_PHOT_MAX} ADU (12-bit data), longest exposure for a peak at 80 % of it"]
        report += self._moon_lines(first)
        report.append("")
        self.exposure_btn.setDisabled(True)
        longest_by_frame = []
        try:
            for path in files:
                lines, longest = self._check_exposure_frame(path, star, depth, work, margin_level)
                report += lines + [""]
                if longest:
                    longest_by_frame.append(longest)
            # The peak changes from frame to frame with the seeing (about 15 %
            # over 5 frames of a real test): the shortest of the longest
            # exposures is the safe one
            if len(longest_by_frame) > 1:
                report += [f"Over {len(longest_by_frame)} frames: {min(longest_by_frame):.0f} s at most "
                           f"(from {min(longest_by_frame):.0f} to {max(longest_by_frame):.0f} s - the seeing)", ""]
        finally:
            self.exposure_btn.setDisabled(False)
            # Siril's working directory back (each frame was measured in exposure_check/)
            cwd = self.current_working_directory
            try:
                self.siril.cmd("cd", f'"{cwd}"' if " " in cwd else cwd)
            except s.SirilError:
                pass

        text = "\n".join(report)
        with open(os.path.join(work, "exposure_check.txt"), "w", encoding="utf-8") as f:
            f.write(text)
        for line in report:
            if line.strip():   # Siril's log refuses an empty message ("unknown interface error")
                self.siril.log(line, LogColor.BLUE)
        QMessageBox.information(self, "Check exposure", text + f"\n\nSaved in {work}")

    @staticmethod
    def _moon_lines(cards):
        """The Moon at the first frame (its DATE-OBS, the DWARF's local time:
        an hour or two off, no matter here) seen from the target in its header."""
        try:
            from astropy.time import Time
            when = Time(str(cards["DATE-OBS"]).replace("Z", ""), format="isot", scale="utc")
            lit, sep = moon_at(when, float(cards["RA"]), float(cards["DEC"]))
        except Exception:
            return []
        line = f"Moon: {100 * lit:.0f} % lit, {sep:.0f}° from the star"
        if lit > 0.5 and sep < 60:
            line += " - a brighter sky: more noise; longer exposures, or a night without it"
        return [line]

    def _check_exposure_frame(self, path, star, depth, work, margin_level):
        """(report lines, longest exposure in s or None) of one test frame (see
        check_exposure())."""
        cards = {key: value for _, key, value, _ in read_fits_cards(path)}
        name = os.path.basename(path)
        try:
            exposure = float(cards.get("EXPTIME") or 0)
        except ValueError:
            exposure = 0.0
        title = f"{name}: {exposure:g} s, gain {cards.get('GAIN', '?')}"
        base = os.path.splitext(name)[0].replace(" ", "_")
        try:
            shutil.copy2(path, os.path.join(work, base + ".fits"))
            self.siril.cmd("cd", f'"{work}"' if " " in work else work)
            self.siril.cmd("load", base + ".fits")
            self.siril.cmd("extract_Green")
            self.siril.cmd("load", "Green_" + base)
            solve = dwarf_platesolve_args(path)
            center = getattr(self, "_check_center", None)
            if center and _header_center(cards) is None:
                solve.insert(0, f"{center[0]:.5f},{center[1]:+.5f}")
            self.siril.cmd("platesolve", *solve)
            csv_name = f"check_{base}.csv"
            try:
                self.siril.cmd("findcompstars", f'"{star}"' if " " in star else star, f"-out={csv_name}")
            except s.SirilError:
                # Its catalog server unreachable: the local Gaia DR3 extract,
                # else APASS from a VizieR mirror, else the AAVSO's comparison
                # stars (online_compstars())
                out = os.path.join(work, csv_name)
                runner = ScriptRunner(self.siril, work, self._build_log)
                if not runner.local_gaia_compstars(star, out) and not online_compstars(star, out)[0]:
                    raise
            # The plate solved green image, measured with astropy (measure_star)
            self.siril.cmd("save", "solved_" + base)
        except (s.SirilError, OSError) as e:
            if "platesolve" in str(e):   # Siril's "Generic error": no or too few stars found
                return [title, "  plate solve failed: no stars or too few found - clouds, mist, the focus?"], None
            return [title, f"  failed: {e}"], None
        solved = next((os.path.join(work, f) for f in sorted(os.listdir(work))
                       if os.path.splitext(f)[0] == "solved_" + base), None)
        if not solved:
            return [title, "  the plate solved image was not saved"], None
        try:
            import warnings
            from astropy.io import fits as _fits
            from astropy.wcs import WCS
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                with _fits.open(solved) as hdul:
                    hdu = hdul[0]
                    data = hdu.data.astype("float64")
                    wcs = WCS(hdu.header)
            if data.ndim == 3:
                data = data[0]
            if data.max() <= 1.5:   # 32-bit float image: 0..1
                data = data * 65535.0
            if not wcs.has_celestial:
                return [title, "  no plate solve in the saved image"], None
        except Exception as e:
            return [title, f"  the plate solved image was not read: {e}"], None

        targets, comps = [], []
        try:
            with open(os.path.join(work, csv_name), encoding="utf-8") as f:
                rows = csv.DictReader(line for line in f if line.strip() and not line.startswith("#"))
                for row in rows:
                    row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
                    try:
                        radec = (float(row["ra"]), float(row["dec"]))
                    except (KeyError, ValueError):
                        continue
                    (targets if row.get("type", "").lower() == "target" else comps).append(radec)
        except OSError as e:
            return [title, f"  comparison stars not read: {e}"], None
        if not targets:
            return [title, "  the star was not found by findcompstars (name, plate solve)"], None

        def _measure(ra, dec):
            try:
                return measure_star(data, wcs, ra, dec)
            except Exception:
                return None

        measured = _measure(*targets[0])
        if measured is None:
            return [title, "  the star was not detected in the frame (out of the field, too faint?)"], None
        peak, background, snr = measured
        lines = [title, f"  {star}: peak {peak:.0f} / {_DWARF_12BIT_PHOT_MAX} ADU ({100 * peak / _DWARF_12BIT_PHOT_MAX:.0f} %), "
                        f"background {background:.0f}, S/N about {snr:.0f}"]
        if peak >= _DWARF_12BIT_PHOT_MAX:
            lines.append("  SATURATED: shorter exposure or lower gain")
        elif exposure > 0 and peak > background:
            longest = exposure * (margin_level - background) / (peak - background)
            model = (cards.get("TELESCOP") or "").replace(" ", "").upper()
            model_max = _MAX_EXPOSURE_BY_TELESCOP.get(model)
            if model_max and longest > model_max:
                longest = model_max
                lines.append(f"  longest exposure at this gain: more than {model_max:g} s, the most on this model:"
                             " raise the gain for more signal")
            else:
                lines.append(f"  longest exposure at this gain: {longest:.0f} s")
        lines.append(f"  S/N at the faintest (-{depth:.2f} mag): about {snr * 10 ** (-0.4 * depth):.0f}")
        comp_peaks = [m for m in (_measure(ra, dec) for ra, dec in comps) if m]
        saturated = sum(1 for m in comp_peaks if m[0] >= _DWARF_12BIT_PHOT_MAX)
        lines.append(f"  comparison stars: {len(comps)} listed, {len(comp_peaks)} measured, {saturated} saturated")
        return lines, (longest if peak < _DWARF_12BIT_PHOT_MAX and exposure > 0 and peak > background else None)

    def _generate_photometry_script(self, data: dict, cwd: str):
        """The "📈 Photometry" option: the star and the UTC offset asked, then
        photometry_script() (its questions in dialogs). Returns (ssf_path,
        lines), or None when cancelled or not possible."""
        lights_dir = os.path.join(cwd, "lights")
        lights = sorted(
            os.path.join(lights_dir, f) for f in os.listdir(lights_dir)
            if f.lower().endswith((".fits", ".fit", ".fts"))
        ) if os.path.isdir(lights_dir) else []
        if not lights:
            QMessageBox.warning(
                self, "Photometry",
                "No light FITS directly in lights/ (a mosaic session can't be measured).",
            )
            return None

        session = data.get("session", {})
        star, ok = QInputDialog.getText(
            self, "Photometry",
            "Variable star (name known to Siril / SIMBAD, e.g. RZ Cas):",
            text=session.get("target", ""),
        )
        star = " ".join(star.split())
        if not ok or not star:
            return None
        # The DWARF writes its local time in DATE-OBS: its UTC offset, the
        # session's site's at that date by default (its timezone, daylight
        # saving included), else this PC's
        first = {key: value for _, key, value, _ in read_fits_cards(lights[0])}
        day = str(first.get("DATE-OBS", ""))[:10]
        site = data.get("site") if isinstance(data.get("site"), dict) else {}
        site_zone = (site.get("timezone") or "").strip()
        default_offset = site_utc_offset_hours(first.get("DATE-OBS", ""), site_zone)
        if default_offset is not None:
            default_label = f"{site_zone} on {day}: {default_offset:+g}"
        else:
            default_offset = local_utc_offset_hours(first.get("DATE-OBS", ""))
            default_label = f"this PC on {day}: {default_offset:+g}"
            if site_zone:
                default_label += f"; unknown timezone {site_zone!r} for the session's site"
        utc_offset, ok = QInputDialog.getDouble(
            self, "Photometry",
            "The DWARF writes its local time in DATE-OBS.\n"
            f"UTC offset of that time, in hours ({default_label}):",
            default_offset, -14.0, 14.0, 2,
        )
        if not ok:
            return None

        return photometry_script(
            data, cwd, star, utc_offset,
            log=lambda text: self.siril.log(text, LogColor.BLUE),
            warn=lambda text: QMessageBox.warning(self, "Photometry", text),
            resume=lambda n_green: getattr(self, "_resume_photometry", False) or QMessageBox.question(
                self, "Photometry",
                f"process/ already holds the {n_green} green images of an earlier run.\n"
                "Resume from the plate solve (calibration and green channel not done again)?",
            ) == QMessageBox.StandardButton.Yes,
            keep_saturated=lambda saturation: QMessageBox.question(
                self, "Photometry",
                f"Keep the target's saturated images (peak above {saturation} ADU)?\n\n"
                "No (recommended): left out - a saturated star is measured too faint.\n"
                "Yes: kept and flagged (drawn apart, target_saturated in the CSV), e.g. to compare with "
                "another software's curve; the comparison stars are still left out above it.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
            ) == QMessageBox.StandardButton.Yes,
            aavso=self.aavso_checkbox.isChecked(),
        )

    def build_mosaic_from_restacked(self):
        """Collect RESTACKED_ tiles from the last loaded siril_megastack.json,
        extract their stacked-16 FITS (direct file, or from a stacked-16*.zip
        for _MOSAIC_ sessions), then stitch them with Siril's astrometric
        mosaic alignment (seqplatesolve + seqapplyreg -framing=max + stack
        -maximize -overlap_norm).
        """
        data = self._last_megastack_data
        if not data:
            QMessageBox.warning(self, "No Megastack loaded", "Load a siril_megastack.json first.")
            return

        groups = data.get("sessions_by_filter", {})
        restacked_sessions = [
            sess
            for sessions in groups.values()
            for sess in sessions
            if str(sess.get("session_name", "")).startswith("RESTACKED_")
        ]
        if len(restacked_sessions) < 2:
            QMessageBox.warning(
                self, "Not enough tiles",
                "At least 2 RESTACKED_ sessions are needed to build a mosaic."
            )
            return

        obj = data.get("object", "Unknown").replace(" ", "_")
        self.current_working_directory = self.siril.get_siril_wd()
        self._mosaic_tiles_dir = os.path.join(self.current_working_directory, f"mosaic_tiles_{obj}")
        self._mosaic_object = obj

        # Detect any stack_*.fit(s) produced by a previous Build Sessions run
        # in the current working directory — offer to include them as extra tiles
        existing_stacks = sorted(
            os.path.join(self.current_working_directory, f)
            for f in os.listdir(self.current_working_directory)
            if f.lower().startswith("stack_") and f.lower().endswith((".fit", ".fits"))
        )
        include_stacks = []
        if existing_stacks:
            stack_names = "\n".join(f"  • {os.path.basename(f)}" for f in existing_stacks)
            reply_stacks = QMessageBox.question(
                self, "Include Build Sessions stacks?",
                f"Found {len(existing_stacks)} stack(s) from a previous Build Sessions run:\n\n"
                f"{stack_names}\n\n"
                "Include them as extra tiles in the mosaic?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if reply_stacks == QMessageBox.StandardButton.Yes:
                include_stacks = existing_stacks

        total_tiles = len(restacked_sessions) + len(include_stacks)
        extra_info = (
            f" + {len(include_stacks)} Build Sessions stack(s)" if include_stacks else ""
        )
        reply = QMessageBox.question(
            self, "Build Mosaic",
            f"Found {len(restacked_sessions)} RESTACKED_ session(s){extra_info} for {obj}.\n"
            f"Total tiles: {total_tiles}\n\n"
            f"Tiles will be extracted to:\n{self._mosaic_tiles_dir}\n\n"
            "Proceed?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Yes,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self._mosaic_include_stacks = include_stacks

        self.mosaic_btn.setDisabled(True)
        self.json_btn.setDisabled(True)
        self.copy_btn.setDisabled(True)
        self.progressbar.setMaximum(0)  # indeterminate while extracting
        self.progress_label.setText("extracting…")

        self.mosaicExtractThread = MosaicTileExtractThread(restacked_sessions, self._mosaic_tiles_dir)
        self.mosaicExtractThread.progress.connect(self._mosaic_extract_progress)
        self.mosaicExtractThread.done.connect(self._mosaic_extract_done)
        self.mosaicExtractThread.start()

    def _mosaic_extract_progress(self, value):
        """Progress callback for tile extraction (indeterminate progress bar)."""
        self.progress_label.setText(f"extracting… {value} tile(s)")

    def _mosaic_extract_done(self, tile_count, errors):
        """Called when tile extraction finishes — runs the Siril astrometric
        mosaic pipeline on the extracted tiles."""
        self.json_btn.setDisabled(False)
        self.copy_btn.setDisabled(False)
        self.progressbar.setMaximum(1)
        self.progressbar.setValue(0)

        if errors:
            for msg in errors:
                self.siril.log(f"[mosaic] {msg}", LogColor.SALMON)

        if tile_count < 2:
            self.progress_label.setText("failed")
            self.mosaic_btn.setDisabled(False)
            QMessageBox.warning(
                self, "Mosaic build failed",
                f"Only {tile_count} usable tile(s) extracted — need at least 2.\n"
                "Check the Siril log for details."
            )
            return

        self.siril.log(f"[mosaic] {tile_count} tile(s) extracted to {self._mosaic_tiles_dir}", LogColor.GREEN)

        # Copy any Build Sessions stacks the user chose to include as extra tiles
        extra_stacks = getattr(self, "_mosaic_include_stacks", [])
        for stack_path in extra_stacks:
            ext = os.path.splitext(stack_path)[1]
            dest_name = f"tile_stack_{os.path.basename(stack_path)}"
            dest_path = os.path.join(self._mosaic_tiles_dir, dest_name)
            try:
                shutil.copy2(win_long_path(stack_path), win_long_path(dest_path))
                tile_count += 1
                self.siril.log(f"[mosaic] Added stack tile: {dest_name}", LogColor.GREEN)
            except Exception as e:
                self.siril.log(f"[mosaic] Could not copy {stack_path}: {e}", LogColor.SALMON)

        self.progress_label.setText("registering…")

        seq_basename = f"mosaic_{self._mosaic_object}_"
        try:
            # Siril's command parser re-tokenizes the reconstructed command
            # line and splits on whitespace, so paths containing spaces (like
            # this one, under "Test Siril") must be quoted, same as in a .ssf
            # script file.
            self.siril.cmd("cd", f'"{self._mosaic_tiles_dir}"')
            actual_wd = self.siril.get_siril_wd()
            self.siril.log(f"[mosaic] CWD after cd: {actual_wd}", LogColor.BLUE)
            # Astrometric mosaic alignment (seqplatesolve + seqapplyreg
            # -framing=max + stack -maximize) requires Siril 1.4.0+
            self.siril.cmd("requires", "1.4.0")
            self.siril.cmd("link", seq_basename)
            # Use the local Gaia DR3 catalogue explicitly: with a local
            # catalogue, Siril re-reads each image's own header coordinates
            # individually (rather than fetching one shared online catalogue
            # for the whole sequence), and also enables the automatic
            # "near solve" search cone if the initial solve fails — both of
            # which matter here since tiles come from different Dwarf
            # devices/sensors with different framing and pixel scale.
            self.siril.cmd("seqplatesolve", seq_basename, "-catalog=localgaia")
            self.siril.cmd("seqapplyreg", seq_basename, "-framing=max")
            stack_args = [
                "stack", f"r_{seq_basename}", "rej", "3", "3",
                "-norm=addscale", "-maximize", "-overlap_norm",
                "-output_norm", "-rgb_equal",
            ]
            if self.feather_checkbox.isChecked():
                stack_args.append(f"-feather={self.feather_spinbox.value()}")
            stack_args.append(f"-out={self._mosaic_object}_mosaic")
            self.siril.cmd(*stack_args)
        except s.CommandError as e:
            self.progress_label.setText("failed")
            self.mosaic_btn.setDisabled(False)
            self.siril.log(f"[mosaic] Siril command failed: {e}", LogColor.RED)
            if "null matrices" in str(e).lower():
                hint = (
                    "This usually means most tiles failed plate solving.\n\n"
                    "Make sure a local star catalogue (Gaia DR3 or KStars NOMAD) is "
                    "installed in Siril's preferences — without one, only a single "
                    "online star catalogue is fetched for the whole sequence, which "
                    "often fails for tiles from different Dwarf devices/sensors.\n\n"
                )
            else:
                hint = ""
            QMessageBox.critical(
                self, "Mosaic build failed",
                f"A Siril command failed while building the mosaic:\n{e}\n\n"
                f"{hint}Check the Siril log for details."
            )
            return
        finally:
            try:
                self.siril.cmd("cd", f'"{self.current_working_directory}"')
            except Exception:
                pass

        self.progress_label.setText("completed")
        self.mosaic_btn.setDisabled(False)
        result_path = os.path.join(self._mosaic_tiles_dir, f"{self._mosaic_object}_mosaic.fit")
        self.siril.log(f"[mosaic] Mosaic complete: {result_path}", LogColor.GREEN)
        QMessageBox.information(
            self, "Mosaic complete",
            f"Mosaic built from {tile_count} tile(s).\n\nResult saved as:\n{result_path}"
        )

    def close_dialog(self):
        try:
            self.siril.disconnect()
        except Exception:
            pass  # Ignore disconnect errors
        self.close()

    def print_footer(self):
        self.siril.log(
            f"Finished at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            LogColor.GREEN,
        )

    def save_presets(self):
        """Save current settings and session data to preset file"""
        # Collect settings
        presets = {
            "archive_dir": self.archive_dir,
        }

        # Create presets directory if it doesn't exist
        presets_file = os.path.join(self.siril.get_siril_configdir(), PRESET_FILE)

        try:
            with open(presets_file, "w") as f:
                json.dump(presets, f, indent=4)
            self.siril.log(f"Saved preset to {presets_file}", LogColor.GREEN)
        except Exception as e:
            self.siril.log(
                f"Failed to save presets to {presets_file}: {e}", LogColor.RED
            )

    def load_presets(self):
        """Load settings and session data from preset file"""
        presets_file = os.path.join(self.siril.get_siril_configdir(), PRESET_FILE)
        try:
            presets = None
            if os.path.exists(presets_file):
                self.siril.log(
                    f"Loading preset from {presets_file}",
                    LogColor.GREEN,
                )
                with open(presets_file) as f:
                    presets = json.load(f)
            else:
                # If default presets don't exist, use defaults
                presets = json.loads(PRESET_JSON)
                self.siril.log(
                    "No presets file found.",
                    LogColor.GREEN,
                )

            self.archive_dir = presets.get("archive_dir", None)

        except Exception as e:
            self.siril.log(
                f"Error loading presets from {presets_file}: {str(e)}", LogColor.RED
            )

    def session_selected(self):
        """collect the selected sessions"""
        selection = self.session_listbox.selectedItems()
        lights_count = 0
        self.selected_sessions = []
        if self.selected_target is None:
            return
        for item in selection:
            i = self.session_list.index(item.text())
            if self.selected_target.sessions is None:
                continue
            self.selected_sessions.append(self.selected_target.sessions[i])
            lights_count += self.selected_target.sessions[i].stacked
        self.progress_label.setText(f"0 / {lights_count}")
        if lights_count > 0:
            self.copy_btn.setDisabled(False)
        else:
            self.copy_btn.setDisabled(True)

    def target_selected(self):
        """chose the selected target and update the session list"""
        selection = self.target_listbox.selectedItems()
        self.session_listbox.clear()
        self.session_list = []
        self.selected_target = None
        self.info_box.clear()
        self.thumb.clear()
        if len(selection) == 1:
            i = self.target_list.index(selection[0].text())
            self.selected_target = self.targets[i]
            for s in self.selected_target.sessions:
                self.session_list.append(
                    f"{s.calendardate}: {s.stacked} x {s.exposure}s / {s.gain}g, {s.ir}"
                )
            self.session_listbox.addItems(self.session_list)
            first = self.selected_target.sessions[0]
            ra, dec = (f"{v:.2f}" if isinstance(v, (int, float)) else (v or "unknown")
                       for v in (first.ra, first.dec))
            self.info_box.setText(f"RA: {ra}\nDEC:{dec}\n")
            thumb = QPixmap(first.thumbnail).scaledToHeight(self.thumb.height())
            self.thumb.setPixmap(thumb)

    def read_shots_info(self, path):
        """A session's shotsInfo.json as a dict, empty when missing or unreadable"""
        for name in ("shotsInfo.json", "shotsinfo.json"):
            info_file = os.path.join(path, name)
            if not os.path.isfile(info_file):
                continue
            try:
                with open(info_file, encoding="utf-8") as fp:
                    info = json.load(fp)
                if isinstance(info, dict):
                    return info
                error = "unexpected content"
            except (OSError, ValueError) as e:
                error = e
            self.siril.log(f"Cannot read {info_file}: {error}", LogColor.SALMON)
            break
        return {}

    def parse_foldername(self, path):
        """Helper function parsing folder names according to usualy Dwarf Lab naming scheme"""
        foldername = os.path.basename(path)
        parts = foldername.split("_")
        if "RESTACKED" in parts:
            # RESTACK sessions have a different format
            self.siril.log(
                f"skip MegaStack of {parts[3]} - {parts[4]} - {parts[5]}",
                LogColor.BLUE,
            )
        else:
            if len(parts) != 9:
                self.siril.log(
                    f"Path name '{os.path.basename(path)}' does not match the expected pattern",
                    LogColor.BLUE,
                )
            else:
                try:
                    session = Session(
                        path, parts[2], parts[3], parts[5], parts[7], parts[8]
                    )
                except ValueError:
                    self.siril.log(f"Invalid date in the path name '{foldername}'", LogColor.BLUE)
                    return None
                # add more info from shotsInfo.json if available - some of it may
                # be missing (older DWARF firmware: no temperatures, no filter)
                info = self.read_shots_info(path)
                session.ir = info.get("ir") or "unknown"
                session.taken = info.get("shotsTaken") or 0
                session.stacked = info.get("shotsStacked") or 0
                session.ra = info.get("RA")
                session.dec = info.get("DEC")
                session.min_temp = info.get("minTemp")
                session.max_temp = info.get("maxTemp")
                if not os.path.isfile(session.thumbnail):
                    session.thumbnail = ""
                return session
        return None

    def parse_filetree(self, path):
        """walk the archive path and collect dir names matching dwarf naming schema"""
        if path is None:
            return []
        path = os.path.abspath(path)
        self.siril.log(
            f"Parsing '{path}'",
            LogColor.BLUE,
        )
        skip_folders = ["Thumbnail", "", "Solving_Failed", "CALI_FRAME", "DWARF_DARK", "_PHOTOMETRY"]
        session_folders = []
        sessions = []

        for root, folders, _ in os.walk(path):
            for folder in list(folders):
                if folder in skip_folders:
                    folders.remove(folder)
                    continue
                if len(folder) == 0:
                    folders.remove(folder)
                    continue
                if "DWARF_RAW_" in folder and "_MOSAIC_" not in folder:
                    session_folders.append(os.path.join(root, folder))

        for f in session_folders:
            session = self.parse_foldername(f)
            if session is not None:
                sessions.append(session)
        return sessions

    def get_targets(self, sessions):
        """inspect the collected sessions and retrieve a list of targets"""
        targets = []

        sessions_by_target = sorted(sessions, key=lambda s: (s.target, s.cam, s.date))
        last = ""
        target = None
        for session in sessions_by_target:
            if session is None:
                continue
            if session.target != last:
                last = session.target
                target = Target(session.target)
                targets.append(target)
            if target is not None:
                target.add_session(session)

        return targets

    def refresh_target_list(self):
        """action for refresh button, rescan the archive"""
        self.target_listbox.clear()  # clear QListWidget instead of delete()
        self.target_list = []
        self.siril.log(f"Showing {self.archive_dir}", LogColor.BLUE)

        for t in self.targets:
            self.target_list.append(
                f"{t.target} ({len(t.sessions)}x {t.sessions[0].cam.capitalize()})"
            )
        self.target_listbox.addItems(self.target_list)


class ScriptRunner:
    """Runs a generated .ssf script line by line: Siril's commands sent to
    Siril, the "# PYTHON_..." lines done in Python (plate solve image by
    image, comparison stars, photometry, clean-up). Shared by Build Sessions
    (this script, in Siril) and Scope Archive's automatic photometry (Siril
    driven through pySiril, no window - user-asked Oct 2026).

    siril: .cmd(*args) (raises s.SirilError / s.CommandError) and
    .log(text, color); build_log(text): one line in build_sessions.log;
    progress(done, total, step); idle(): the window kept alive; run_cmd: how
    a long command is sent (Build Sessions: in a thread, the time shown).
    stop_requested: set from another thread, the run stops at the next line
    or image. aavso_fallback: no AAVSO sequence -> the other comparison stars
    instead of a stop. reuse_compstars: findcompstars replaced by the star's
    last list when it has one."""

    def __init__(self, siril, cwd, build_log, progress=None, idle=None, run_cmd=None, log_path=None,
                 aavso_fallback=False):
        self.siril = siril
        self.cwd = cwd
        self.build_log = build_log
        self.progress = progress or (lambda done, total, step="": None)
        self.idle = idle or (lambda: None)
        self.run_cmd = run_cmd or siril.cmd
        self.log_path = log_path or os.path.join(cwd, "build_sessions.log")
        self.aavso_fallback = aavso_fallback
        self.stop_requested = False
        self.reuse_compstars = True   # findcompstars: the star's last list when it has one
        self.keep_previous = False    # archive_photometry: earlier results moved to previous/
        self.use_seqplatesolve = True  # the sequence at once, then image by image what it left
        # differential_light_curve(progress=, **kwargs) run by this instead (Scope
        # Archive: in a process of its own)
        self.run_photometry = None
        self.options, self.roots, self.notes = {}, [], []
        self.summary = None
        self.error = None   # (the step or command that failed, why), for Build Sessions' message

    def run_script(self, ssf_path, lines):
        """True when every line ran; False on a failed command or a stop
        (in build_sessions.log), the failure in self.error. Raises SirilGone
        when Siril is gone."""
        ran_ok = True
        self.error = None
        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                continue
            if self.stop_requested:
                self.build_log("stopped")
                ran_ok = False
                break
            # A sequence's images deleted once the next step made its own:
            # # PYTHON_CLEANUP_SEQ <folder>|<prefix> - before PYTHON_CLEANUP
            # (paths / globs, the stacking scripts'), which took these lines
            # and found nothing (user's 509-image run, Oct 2026)
            if line.startswith("# PYTHON_CLEANUP_SEQ"):
                folder, prefix = line[len("# PYTHON_CLEANUP_SEQ"):].strip().split("|")
                self.build_log(line)
                removed, size, failed = self.remove_sequence_files(folder, prefix)
                self.build_log(f"  {removed} {prefix}* file(s) removed ({size / 1e9:.1f} GB)"
                                + (f", {failed} still in use" if failed else ""))
                continue
            # Python-side cleanup: # PYTHON_CLEANUP <path_or_glob>
            # Executed by Python (not sent to Siril) to free disk space
            # as processing progresses. Supports glob patterns (*) and
            # plain paths (files or directories).
            if line.startswith("# PYTHON_CLEANUP"):
                cleanup_arg = line[len("# PYTHON_CLEANUP"):].strip()
                if cleanup_arg:
                    import glob as _glob
                    targets = _glob.glob(cleanup_arg)
                    if not targets:
                        targets = [cleanup_arg]  # try as literal path
                    for target in targets:
                        try:
                            if os.path.isdir(target):
                                shutil.rmtree(target)
                                self.siril.log(f"[cleanup] Removed dir: {target}", LogColor.BLUE)
                            elif os.path.isfile(target):
                                os.remove(target)
                                self.siril.log(f"[cleanup] Removed: {target}", LogColor.BLUE)
                        except Exception as e:
                            self.siril.log(f"[cleanup] Could not remove {target}: {e}", LogColor.SALMON)
                continue
            # Python-side photometry: # PYTHON_PHOTOMETRY <folder>|<sequence>|<saturation>
            # Python-side plate solve (the sequence, then image by image): # PYTHON_PLATESOLVE <folder>|<sequence>|<args>
            if line.startswith("# PYTHON_PLATESOLVE"):
                self.build_log(line)
                folder, seq_name, solve_args = line[len("# PYTHON_PLATESOLVE"):].strip().split("|")
                if not self.platesolve_images(folder, seq_name, solve_args.split()):
                    self.error = (f"plate solve of {seq_name}", "no image could be solved")
                    ran_ok = False
                    break
                continue
            if line.startswith("# PYTHON_AAVSO_SEQUENCE"):
                self.build_log(line)
                star, out = (line[len("# PYTHON_AAVSO_SEQUENCE"):].strip().split("|") + ["comparison_stars.csv"])[:2]
                folder = next((ln.strip()[len("# PYTHON_PHOTOMETRY"):].strip().split("|")[0]
                               for ln in lines if ln.strip().startswith("# PYTHON_PHOTOMETRY ")),
                              os.path.join(self.cwd, "process"))
                out_path = out if os.path.isabs(out) else os.path.join(folder, out)
                chart, why = aavso_sequence(star, out_path)
                if not chart:
                    # Offline: the star's last AAVSO list, when it has one
                    known = archived_compstars(star, _script_roots(lines), aavso=True)
                    if known and compstars_chart(known):
                        shutil.copyfile(known, out_path)
                        chart = compstars_chart(known)
                        self.build_log(f"  {why} - the star's last AAVSO sequence used: {known}")
                if not chart and self.aavso_fallback:
                    # Scope Archive's automatic photometry (user-asked Oct 2026):
                    # the other comparison stars instead of a stop - the light
                    # curve then not exportable to the AAVSO
                    self.build_log(f"  no AAVSO sequence for {star}: {why} - findcompstars instead")
                    self.notes.append(f"  no AAVSO sequence for {star} ({why}): other comparison stars, "
                                      "not exportable to the AAVSO")
                    line = f'findcompstars "{star}" -out={out}'
                elif not chart:
                    self.build_log(f"  no AAVSO sequence for {star}: {why} - untick AAVSO sequence "
                                    "(other comparison stars), or request one from the AAVSO (VSP)")
                    self.siril.log(f"[build] No AAVSO sequence for {star}: {why}", LogColor.RED)
                    self.error = (f"AAVSO sequence for {star}", why)
                    ran_ok = False
                    break
                else:
                    self.build_log(f"  AAVSO sequence, chart {chart} -> {out_path}")
                    continue
            if line.startswith("# PYTHON_PHOTOMETRY_OPTIONS"):   # {"keep_saturated": ...}
                try:
                    self.options = json.loads(line[len("# PYTHON_PHOTOMETRY_OPTIONS"):].strip() or "{}")
                except ValueError:
                    self.options = {}
                continue
            if line.startswith("# PYTHON_PHOTOMETRY_ROOTS"):   # the other drives, for combine_star_sessions
                try:
                    self.roots = json.loads(line[len("# PYTHON_PHOTOMETRY_ROOTS"):].strip() or "[]")
                except ValueError:
                    self.roots = []
                continue
            if line.startswith("# PYTHON_PHOTOMETRY"):
                self.build_log(line)
                fields = line[len("# PYTHON_PHOTOMETRY"):].strip().split("|")
                folder, seq_name, saturation = fields[:3]
                utc_offset = float(fields[3]) if len(fields) > 3 else 0.0
                session_dir = fields[4] if len(fields) > 4 else ""
                astronomy_root = fields[5] if len(fields) > 5 else ""
                try:   # the session's site, for the airmass
                    site = (float(fields[6]), float(fields[7]), fields[8] if len(fields) > 8 else "")
                except (IndexError, ValueError):
                    site = None
                try:
                    s.ensure_installed(["astropy", "matplotlib"])
                    frames = sorted(
                        os.path.join(folder, f) for f in os.listdir(folder)
                        if f.startswith(seq_name + "_") and f.lower().endswith((".fit", ".fits", ".fts"))
                    )
                    reported = {"done": None}

                    def _progress(done, total):
                        # The script's window kept alive, and where it is in Siril's log
                        if self.stop_requested:
                            raise RuntimeError("stopped")
                        if done == reported["done"]:
                            return     # said already
                        reported["done"] = done
                        self.progress(done, total, "photometry")
                        if done == total or done % 10 == 0:
                            self.build_log(f"photometry: {done} / {total} images measured")
                            self.siril.log(f"[photometry] {done} / {total} images measured", LogColor.BLUE)
                        if done == total and total:
                            # Then zero points, field survey, extrema, plots:
                            # half a minute or more with nothing counted (user-
                            # reported Nov 2026) - said, its time shown
                            self.build_log("analysis: zero points, comparison stars' variability, extrema, plots")
                            self.progress(0, 0, "analysis")
                        self.idle()

                    self.siril.log(f"[photometry] {len(frames)} images to measure", LogColor.BLUE)
                    # The star's elements for its times of maximum / minimum and O-C (VSX)
                    target_stars = read_compstars_csv(os.path.join(folder, "comparison_stars.csv"))
                    elements, vsx_errors = None, []
                    if target_stars:
                        found = vsx_star(target_stars[0]["name"], errors=vsx_errors)
                        own = user_elements(target_stars[0]["name"])
                        if own:
                            # Your elements (Astro Dwarf Session), VSX's type
                            vartype = (found or {}).get("type") or own["type"]
                            elements = {"period": own["period"], "epoch": own["epoch"], "type": vartype,
                                        "source": f"your elements, {vartype or 'type unknown'}"}
                        elif found:
                            elements = {"period": found.get("period"), "epoch": found.get("epoch"),
                                        "type": found.get("type"),
                                        "source": f"VSX, {found.get('type') or 'type unknown'}"}
                        else:
                            elements = {"error": f"VSX: {vsx_errors[0] if vsx_errors else 'not found'}"}
                    photometry = dict(
                        files=frames, stars=read_compstars_csv(os.path.join(folder, "comparison_stars.csv")),
                        out_csv=os.path.join(folder, f"light_curve_{seq_name}.csv"),
                        saturation=float(saturation) or None, utc_offset_h=utc_offset, site=site,
                        keep_saturated=bool(self.options.get("keep_saturated")),
                        session_name=os.path.basename(os.path.normpath(session_dir)) if session_dir else "",
                        elements=elements,
                        chart=compstars_chart(os.path.join(folder, "comparison_stars.csv")),
                    )
                    if self.run_photometry is not None:   # Scope Archive: in another process
                        summary = self.run_photometry(photometry, _progress)
                    else:
                        summary = differential_light_curve(progress=_progress, **photometry)
                    stars = read_compstars_csv(os.path.join(folder, "comparison_stars.csv"))
                    self.build_log("\n".join(summary))
                    n_measured = len(summary)
                    failed, archive_error = [], None
                    try:
                        archived = archive_photometry(folder, seq_name, session_dir,
                                                      stars[0]["name"] if stars else "target",
                                                      extra=(ssf_path, self.log_path),
                                                      root=astronomy_root, failed=failed,
                                                      keep_previous=self.keep_previous)
                    except OSError as e:
                        archived, archive_error = None, e
                        summary.append(f"  results not archived: {e}")
                    for name, e in failed:
                        summary.append(f"  {name} not updated - open in another program (Excel, an image "
                                       f"viewer)? Close it and run again ({e})")
                    if archived:
                        summary.append(f"  archived with the session -> {archived}")
                        try:   # with the star's other sessions
                            summary += combine_star_sessions(os.path.dirname(archived),
                                                             self.roots)
                        except OSError as e:
                            summary.append(f"  sessions not put together - a combined_* file open in another "
                                           f"program (Excel, an image viewer)? Close it and run again ({e})")
                        except Exception as e:
                            summary.append(f"  sessions not put together: {e}")
                    elif session_dir and archive_error is None:
                        summary.append(f"  not archived: session folder not reachable ({session_dir})")
                    for text in summary:
                        self.siril.log(text, LogColor.GREEN)
                    self.build_log("\n".join(summary[n_measured:]))   # where it was archived
                    self.summary = self.notes + summary
                except Exception as e:
                    self.siril.log(f"[build] Photometry failed: {e}", LogColor.RED)
                    self.error = ("photometry", e)
                    ran_ok = False
                    break
                continue
            if line.startswith("#"):
                continue
            try:
                args = shlex.split(line)
            except ValueError as e:
                self.siril.log(f"[build] Could not parse line '{line}': {e}", LogColor.RED)
                self.error = (line, f"could not parse this line: {e}")
                ran_ok = False
                break
            if not args:
                continue
            # Siril's command parser re-tokenizes the reconstructed
            # command line and splits on whitespace, so any argument
            # containing a space (e.g. a path under "Test Siril") must
            # be re-quoted here, same as it was originally in the .ssf
            # text — shlex.split() above already stripped those quotes.
            quoted_args = [f'"{a}"' if " " in a else a for a in args]
            self.build_log(line)
            if args[0] == "findcompstars" and len(args) > 1 and self.reuse_compstars:
                # The star measured before: its last session's list, not
                # asked again (user-asked Oct 2026: the same stars every
                # night, the O-C comparable - and no 20 s wait on
                # SIMBAD while Strasbourg is down)
                known = archived_compstars(args[1], _script_roots(lines), aavso=False)
                if known:
                    out = next((a.split("=", 1)[1] for a in args if a.startswith("-out=")),
                               "comparison_stars.csv")
                    folder = next((ln.strip()[len("# PYTHON_PHOTOMETRY"):].strip().split("|")[0]
                                   for ln in lines if ln.strip().startswith("# PYTHON_PHOTOMETRY ")),
                                  os.path.join(self.cwd, "process"))
                    out_path = out if os.path.isabs(out) else os.path.join(folder, out)
                    try:
                        shutil.copyfile(known, out_path)
                        self.siril.log(f"[build] comparison stars of the star's last session: {known}",
                                       LogColor.GREEN)
                        self.build_log(f"  comparison stars of the star's last session used: {known}")
                        continue
                    except OSError as copy_error:
                        self.build_log(f"  earlier comparison stars not copied: {copy_error} - asked to Siril")
            try:
                self.run_cmd(*quoted_args)
            except (s.CommandError, s.SirilError) as e:   # refused, or Siril no longer answering
                if args[0] == "findcompstars" and len(args) > 1 and not _siril_gone(e):
                    # The catalog server unreachable (APASS / NOMAD are
                    # only online): APASS from a VizieR mirror, else the
                    # AAVSO's comparison stars, else the star's list from
                    # an earlier run
                    out = next((a.split("=", 1)[1] for a in args if a.startswith("-out=")),
                               "comparison_stars.csv")
                    folder = next((ln.strip()[len("# PYTHON_PHOTOMETRY"):].strip().split("|")[0]
                                   for ln in lines if ln.strip().startswith("# PYTHON_PHOTOMETRY ")),
                                  os.path.join(self.cwd, "process"))
                    out_path = out if os.path.isabs(out) else os.path.join(folder, out)
                    self.build_log(f"  failed: {e} - comparison stars asked elsewhere")
                    self.idle()
                    # The star's earlier list (the same stars as its other
                    # sessions, more than the AAVSO's - user's DY Peg, Oct
                    # 2026: 17 against 4); else the local Gaia DR3 extract
                    # (no server); else APASS from a mirror; else the
                    # AAVSO's (VSP)
                    known = archived_compstars(args[1], _script_roots(lines), aavso=False)
                    if known:
                        try:
                            shutil.copyfile(known, out_path)
                            self.siril.log(f"[build] findcompstars failed ({e}) - the comparison stars of an "
                                           f"earlier run used: {known}", LogColor.SALMON)
                            self.build_log(f"  comparison stars of an earlier run used: {known}")
                            continue
                        except OSError as copy_error:
                            self.build_log(f"  earlier comparison stars not copied: {copy_error}")
                    source = self.local_gaia_compstars(args[1], out_path)
                    if not source:
                        source, why = online_compstars(args[1], out_path, sources=("apass",))
                        if not source:
                            self.build_log(f"  APASS not found on the mirrors: {why}")
                    if source:
                        self.siril.log(f"[build] findcompstars failed ({e}) - comparison stars from {source}",
                                       LogColor.SALMON)
                        self.build_log(f"  comparison stars from {source} -> {out_path}")
                        continue
                    source, why = online_compstars(args[1], out_path, sources=("vsp",))
                    if source:
                        self.siril.log(f"[build] findcompstars failed ({e}) - comparison stars from {source}",
                                       LogColor.SALMON)
                        self.build_log(f"  comparison stars from {source} -> {out_path}")
                        continue
                    self.build_log(f"  not found at the AAVSO either: {why}")
                self.siril.log(f"[build] Command '{line}' failed: {e}", LogColor.RED)
                self.build_log(f"  failed: {e}")
                self.error = (line, e)
                ran_ok = False
                break
        return ran_ok

    def platesolve_images(self, folder, seq_name, solve_args):
        """platesolve of each image of the sequence, saved with its solution,
        the progress shown between images (Siril's log, build_sessions.log,
        the progress bar). An image that can't be solved is left as it is
        (the photometry skips it). The first solved image is left loaded, for
        findcompstars. False when none could be solved."""
        frames = sorted(
            f for f in os.listdir(folder)
            if f.startswith(seq_name + "_") and f.lower().endswith((".fit", ".fits", ".fts"))
        )
        solved, failed, first_solved = 0, [], None
        self.siril.cmd("cd", f'"{folder}"' if " " in folder else folder)
        # The whole sequence first, by Siril itself (user-tested Oct 2026: 509
        # images in 1 min 41 s, none failed - image by image took half an
        # hour, and Siril's window crashed at the 177th, redrawing each
        # image). It writes the solution in each image's header, read below:
        # what it left unsolved is then tried image by image.
        # Not through Scope Archive's pipe (user-reported Nov 2026: a
        # seqplatesolve without answer for 11 minutes there, 22 s the run
        # before): image by image, about 1 s each without a window
        if self.use_seqplatesolve:
            try:
                self.build_log(f"seqplatesolve {seq_name} {' '.join(solve_args)}")
                self.run_cmd("seqplatesolve", seq_name, *solve_args)
            except s.SirilError as e:
                if _siril_gone(e):
                    raise SirilGone("Plate solve of the sequence stopped.") from e
                self.build_log(f"  seqplatesolve: not every image solved - the rest image by image ({e})")
                self.siril.log(f"[platesolve] seqplatesolve: {e} - image by image", LogColor.SALMON)
        self.siril.cmd("cd", f'"{folder}"' if " " in folder else folder)

        def _solved(frame):
            cards = {key for _, key, _, _ in read_fits_cards(os.path.join(folder, frame))}
            return "CTYPE1" in cards and ("CD1_1" in cards or "CDELT1" in cards)
        # What seqplatesolve left, said before trying it image by image (user-
        # reported Nov 2026: nothing written in the log meanwhile)
        left = sum(1 for f in frames if not _solved(f))
        self.build_log(f"platesolve: {len(frames) - left} / {len(frames)} images solved"
                       + (f", {left} left - tried image by image" if left else ""))
        skipped = errors_in_a_row = 0
        for index, frame in enumerate(frames, 1):
            if self.stop_requested:
                raise RuntimeError("stopped")
            base = os.path.splitext(frame)[0]
            # Solved by seqplatesolve or an earlier run (resumed after a stop): kept as it is
            if _solved(frame):
                solved, skipped = solved + 1, skipped + 1
                first_solved = first_solved or base
                continue
            # Siril's image closed now and then (a 509-image run stopped at the 95th)
            if (index - skipped) % 25 == 0:
                try:
                    self.siril.cmd("close")
                except s.SirilError:
                    pass
            try:
                if self.use_seqplatesolve:   # the few it left: each one said
                    self.build_log(f"  platesolve {frame} ({index} / {len(frames)})")
                self.siril.cmd("load", base)
                self.siril.cmd("platesolve", *solve_args)
                self.siril.cmd("save", base)
                solved += 1
                first_solved = first_solved or base
                errors_in_a_row = 0
            except s.SirilError as e:
                if _siril_gone(e):
                    self.build_log(f"platesolve: Siril gone at image {index} / {len(frames)} "
                                    f"({solved} solved so far)")
                    raise SirilGone(f"Plate solve stopped at image {index} / {len(frames)}, "
                                    f"{solved} solved so far.") from e
                failed.append(frame)
                self.build_log(f"    not solved: {e}")
                self.siril.log(f"[platesolve] {frame}: {e}", LogColor.SALMON)
            except Exception as e:   # not Siril's: an image left out, not the whole run
                failed.append(frame)
                errors_in_a_row += 1
                self.build_log(f"  {frame}: {type(e).__name__}: {e}")
                if errors_in_a_row >= 5:
                    self.build_log("platesolve stopped: 5 errors in a row")
                    break
            self.progress(index, len(frames), "platesolve")
            if index == len(frames) or index % 10 == 0:
                self.build_log(f"platesolve: {index} / {len(frames)} images ({len(failed)} failed"
                                + (f", {skipped} already solved" if skipped else "") + ")")
                self.siril.log(f"[platesolve] {index} / {len(frames)} images ({len(failed)} failed)", LogColor.BLUE)
            self.idle()
        if failed:
            self.siril.log(f"[platesolve] not solved, left out: {', '.join(failed)}", LogColor.SALMON)
        if first_solved:
            # The next step (findcompstars) needs a plate solved image loaded
            self.siril.cmd("load", first_solved)
        return solved > 0

    def remove_sequence_files(self, folder, prefix):
        """The images of the sequence `prefix` (prefix + number .fit/.fits/.fz;
        a link only removes the link) deleted from folder, its .seq kept -
        after the next step used them (Naztronomy's clean_up, user-shared Oct
        2026: 509 images took about 40 GB). Siril's sequence closed first, a
        file still held tried again. (removed, bytes freed, failed)."""
        import time
        try:
            self.siril.cmd("close")
        except s.SirilError:
            pass
        pattern = re.compile(re.escape(prefix) + r"\d+\.(fit|fits|fts)(\.fz)?$", re.IGNORECASE)
        removed = size = failed = 0
        for name in os.listdir(folder):
            if not pattern.match(name):
                continue
            path = os.path.join(folder, name)
            for attempt in range(3):
                try:
                    freed = 0 if os.path.islink(path) else os.path.getsize(path)
                    os.remove(path)
                    removed, size = removed + 1, size + freed
                    break
                except OSError:
                    time.sleep(0.3)
            else:
                failed += 1
        return removed, size, failed

    def local_gaia_compstars(self, target_name, out_path):
        """Comparison stars from Siril's local Gaia DR3 extract
        (gaia_compstars()), the plate solved image loaded: "local Gaia DR3
        (N stars)", or None (no local catalog, the star not in VSX...)."""
        star = simbad_name(target_name)
        found = vsx_star(star, timeout=15) or {}
        if found.get("ra") is None or found.get("dec") is None:
            return None
        v = found.get("max")
        limit = (v if v is not None else 12.0) + _COMP_DV + 0.5
        gaia_csv = os.path.join(os.path.dirname(out_path) or ".", "gaia_field.csv")
        try:
            self.run_cmd("conesearch", f"{limit:.1f}", "-cat=localgaia",
                            f'"-out={gaia_csv}"' if " " in gaia_csv else f"-out={gaia_csv}")
            count = gaia_compstars(gaia_csv, star, float(found["ra"]), float(found["dec"]), v, out_path)
        except Exception as e:      # no local catalog, or Siril refused
            self.build_log(f"  local Gaia DR3 not used: {e}")
            return None
        return f"local Gaia DR3 ({count} stars)" if count else None


class SirilGone(Exception):
    """Siril closed the connection - closed, or crashed (user-reported Oct
    2026: Siril with its window gone at image 175 of a 509-image plate
    solve). Nothing more can be done from this script."""


def _siril_gone(error) -> bool:
    """error, or one of its causes, is Siril's connection lost."""
    while error is not None:
        if isinstance(error, (SirilGone, s.SirilConnectionError)):
            return True
        error = error.__cause__ or error.__context__
    return False


SIRIL_GONE_TEXT = (
    "Siril closed the connection: Siril was closed, or crashed.\n\n"
    "{where}The files made so far are kept. To pick up from there:\n"
    "1. close this window and start Siril again (long series: as last time, Siril started from the terminal),\n"
    "2. run this script, Load Dwarfium JSON, \"Resume (keep the files)\",\n"
    "3. Build Sessions: the images already plate solved are skipped.\n\n"
    "Details in build_sessions.log.")


def _install_excepthook(window):
    """An unhandled Python error in a button's handler written to Siril's
    log, build_sessions.log and a message, instead of PyQt6's default: qFatal,
    the script killed without a word (user-reported Oct 2026: a 509-image run
    stopped at image 95, Windows reporting python.exe / Qt6Core.dll,
    c0000409 code 7 - a fatal app exit). Setting sys.excepthook is what keeps
    PyQt6 from aborting."""
    import traceback

    def _hook(kind, value, tb):
        text = "".join(traceback.format_exception(kind, value, tb))
        try:
            window._build_log("UNEXPECTED ERROR\n" + text)
        except Exception:
            pass
        try:
            for line in text.rstrip().splitlines()[-12:]:
                window.siril.log(line[:400] or " ", LogColor.RED)
        except Exception:
            pass
        try:
            if _siril_gone(value):
                QMessageBox.critical(window, "Dwarfium Archive Selector",
                                     SIRIL_GONE_TEXT.format(where=f"{value}\n\n" if isinstance(value, SirilGone) else ""))
            else:
                QMessageBox.critical(window, "Dwarfium Archive Selector",
                                     f"Unexpected error - the script goes on:\n\n{kind.__name__}: {value}\n\n"
                                     "Details in Siril's log and build_sessions.log.")
        except Exception:
            pass

    sys.excepthook = _hook


def main():
    try:
        app = QApplication(sys.argv)
        window = PreprocessingInterface()
        _install_excepthook(window)
        # Only show window if initialization was successful
        if window.initialization_successful:
            window.show()
            sys.exit(app.exec())
        else:
            # User canceled during initialization - exit gracefully
            sys.exit(0)
    except Exception as e:
        print(f"Error initializing application: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()