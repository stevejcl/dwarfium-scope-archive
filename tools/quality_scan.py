#!/usr/bin/env python3
"""
tools/quality_scan.py — Session quality scorer for Dwarfium Scope Archive.

Computes a quality score (0–100) for each BackupEntry using a two-pass approach:

  Pass 1 — Metadata score (instant, no file I/O):
    - Stack rate  : shotsStacked / shotsToTake         (50%)
    - Exposure    : total exposure time                 (30%)
    - Dark match  : matching dark frames available      (20%)
    → score_A in [0, 100]

  Pass 2 — JPEG image analysis (only if score_A >= threshold, default 40):
    - Dynamic range : spread of pixel histogram         (40%)
    - RMS contrast  : std-dev of pixel values           (40%)
    - Entropy       : information content / detail      (20%)
    → score_C in [0, 100]

  Pass 3 — Focus (only if score_A >= threshold, needs the stacked FITS):
    - median star FWHM (arcsec) and roundness of the stacked FITS
    → focus_factor in (0, 1], multiplies the score: 1 up to ~14", 0.4 at 26",
      0.2 at 40" (blurred hours must not outweigh fewer sharp ones)

  Final score:
    score_A < threshold → quality_score = score_A
    score_A >= threshold → quality_score = (score_A * 0.6 + score_C * 0.4) * focus_factor

Results are stored in the SessionQuality table (created automatically).

Usage:
    python tools/quality_scan.py                      # all unscored sessions
    python tools/quality_scan.py --from 2025-01-01    # date range
    python tools/quality_scan.py --threshold 40       # Pass 2 threshold
    python tools/quality_scan.py --force              # re-score everything
    python tools/quality_scan.py --report             # show scores, no scanning
    python tools/quality_scan.py --dry-run            # preview only
"""

import argparse
import math
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

# ── Project root ─────────────────────────────────────────────────────────────
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from api.dwarf_backup_db import connect_db, DB_NAME
from api.dwarf_backup_fct import is_Restacked, get_total_exposure, get_total_mosaic_exposure, get_directory_size, get_fits_raw_size

# ── ANSI colours ──────────────────────────────────────────────────────────────
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

def _c(color, text): return f"{color}{text}{RESET}"

def _star(score: float) -> str:
    """Convert score to star rating."""
    if score >= 80: return "⭐⭐⭐⭐⭐"
    if score >= 65: return "⭐⭐⭐⭐"
    if score >= 50: return "⭐⭐⭐"
    if score >= 35: return "⭐⭐"
    return "⭐"

def _interp(x: float, points: list) -> float:
    """Piecewise-linear value at x of sorted (x, y) points, held flat outside."""
    if x <= points[0][0]:
        return float(points[0][1])
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return float(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
    return float(points[-1][1])


# Exposure score: (total hours, score)
EXPOSURE_CURVE = [(0.0, 0.0), (1.0, 50.0), (3.0, 80.0), (6.0, 100.0)]

# Focus, measured on the stacked FITS (Siril "Average Gaussian PSF" values of
# two real DWARF 3 Tele sessions, Dec 2026: 2h24 -> FWHM 13.1", good; 3h16 ->
# FWHM 26.2", blurred). Only two reference points: tune these constants.
FOCUS_CURVE = [(14.0, 1.00), (26.0, 0.40), (40.0, 0.20)]   # (mean FWHM arcsec, factor)
ROUNDNESS_CURVE = [(0.50, 0.85), (0.75, 1.00)]              # (minor/major, factor); both reference sessions: 0.78 - 0.79
FOCUS_MIN_STARS = 15     # fewer measurable stars: no focus judgement, no penalty


def _bar(score: float, width: int = 20) -> str:
    """ASCII progress bar."""
    filled = int(score / 100 * width)
    color  = GREEN if score >= 65 else YELLOW if score >= 40 else RED
    return _c(color, "█" * filled) + "░" * (width - filled)


# ── DB setup ─────────────────────────────────────────────────────────────────

def ensure_quality_table(conn: sqlite3.Connection):
    """Create SessionQuality table if it doesn't exist.
    Also migrates existing table to add UNIQUE constraint on backup_entry_id
    (required for ON CONFLICT upsert to work in SQLite).
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS SessionQuality (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            backup_entry_id   INTEGER NOT NULL UNIQUE REFERENCES BackupEntry(id) ON DELETE CASCADE,
            quality_score     REAL,
            total_exp_seconds REAL,
            score_a           REAL,
            score_c           REAL,
            scored_at         TEXT NOT NULL,
            folder_size_bytes INTEGER,
            folder_sized_at   TEXT
        )
    """)
    conn.commit()

    # Migration: if table exists without inline UNIQUE, recreate it
    # Check by looking at the CREATE TABLE statement stored in sqlite_master
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='SessionQuality'"
    ).fetchone()
    if row and 'UNIQUE' not in row[0]:
        # Recreate with UNIQUE constraint
        conn.execute("ALTER TABLE SessionQuality RENAME TO SessionQuality_old")
        conn.execute("""
            CREATE TABLE SessionQuality (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                backup_entry_id   INTEGER NOT NULL UNIQUE REFERENCES BackupEntry(id) ON DELETE CASCADE,
                quality_score     REAL,
                total_exp_seconds REAL,
                score_a           REAL,
                score_c           REAL,
                scored_at         TEXT NOT NULL,
                folder_size_bytes INTEGER,
                folder_sized_at   TEXT
            )
        """)
        conn.execute("""
            INSERT INTO SessionQuality
                (id, backup_entry_id, quality_score, total_exp_seconds, score_a, score_c, scored_at)
            SELECT id, backup_entry_id, quality_score, total_exp_seconds, score_a, score_c, scored_at
            FROM SessionQuality_old
        """)
        conn.execute("DROP TABLE SessionQuality_old")
        conn.commit()
        print("[DB] SessionQuality migrated — UNIQUE constraint added on backup_entry_id")

    # Add folder_size columns if this is an older DB (safe no-op if already present);
    # score_cleared: the score cleared by the user (api/sky_map_hidden.py) -
    # not scored again automatically
    for col, coltype in [("folder_size_bytes", "INTEGER"), ("folder_sized_at", "TEXT"),
                         ("score_cleared", "INTEGER"),
                         ("focus_fwhm_px", "REAL"), ("focus_fwhm_arcsec", "REAL"),
                         ("focus_roundness", "REAL"), ("focus_stars", "INTEGER"),
                         ("focus_factor", "REAL")]:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(SessionQuality)").fetchall()]
        if col not in cols:
            conn.execute(f"ALTER TABLE SessionQuality ADD COLUMN {col} {coltype}")
            conn.commit()


def get_sessions_to_score(conn: sqlite3.Connection,
                           date_from: str | None,
                           date_to:   str | None,
                           force:     bool,
                           backup_drive_id: int | None) -> list[dict]:
    """Return sessions that need scoring: no score yet - their row may
    already exist, created by a size measure (Storage Report, Clean Fits,
    the Dwarf's sizes written to every copy) - not one the user cleared."""
    ensure_quality_table(conn)
    query = """
        SELECT
            BackupEntry.id,
            BackupEntry.session_date,
            BackupEntry.session_dir,
            BackupEntry.backup_drive_id,
            SessionQuality.quality_score,
            DwarfData.shotsStacked,
            DwarfData.shotsToTake,
            DwarfData.exp_time,
            DwarfData.target,
            DwarfData.thumbnail_path,
            DwarfData.stacked_fits_path,
            DwarfData.file_path         AS dwarf_file_path,
            DwarfData.stacked_fits_path,
            BackupDrive.location          AS drive_location,
            BackupDrive.astronomy_dir     AS drive_astro_dir,
            Dwarf.type                    AS dwarf_type
        FROM BackupEntry
        JOIN DwarfData    ON BackupEntry.dwarf_data_id = DwarfData.id
        JOIN BackupDrive  ON BackupEntry.backup_drive_id = BackupDrive.id
        LEFT JOIN Dwarf   ON BackupEntry.dwarf_id = Dwarf.id
        LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
        WHERE BackupEntry.dwarf_data_id IS NOT NULL
    """
    params = []

    if not force:
        # Not "no row": a size measured first creates it without a score,
        # the session was then never scored (user-reported, Oct 2026)
        query += (" AND (SessionQuality.backup_entry_id IS NULL"
                  " OR (SessionQuality.quality_score IS NULL AND COALESCE(SessionQuality.score_cleared, 0) = 0))")

    if date_from:
        query += " AND BackupEntry.session_date >= ?"
        params.append(date_from)
    if date_to:
        query += " AND BackupEntry.session_date <= ?"
        params.append(date_to + " 23:59:59")
    if backup_drive_id:
        query += " AND BackupEntry.backup_drive_id = ?"
        params.append(backup_drive_id)

    query += " ORDER BY BackupEntry.session_date DESC"
    cursor = conn.execute(query, params)
    cols   = [d[0] for d in cursor.description]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]


# ── Pass 1 — Metadata score ──────────────────────────────────────────────────

def score_metadata(session: dict) -> tuple[float, dict]:
    """
    Compute score_A from DB metadata only.
    Returns (score_A, details_dict).
    """
    details = {}

    # ── Stack rate (50%) ─────────────────────────────────────────────────────
    stacked = session.get("shotsStacked") or 0
    total   = session.get("shotsToTake")  or 0
    if total > 0:
        rate = min(stacked / total, 1.0)
    elif stacked > 0:
        rate = 0.8  # shotsToTake unknown but has stacks
    else:
        rate = 0.0
    stack_score = rate * 100
    details["stack_rate"]  = rate
    details["stacked"]     = stacked
    details["total"]       = total

    # ── Total exposure time (30%) ─────────────────────────────────────────────
    # For RESTACK sessions exp_time is NULL — read from FITS header instead
    session_dir     = session.get("session_dir") or ""
    drive_loc       = session.get("drive_location") or ""
    fits_rel        = session.get("stacked_fits_path") or ""
    file_path_rel   = session.get("dwarf_file_path") or ""

    total_exp_s = 0.0
    if is_Restacked(session_dir):
        # Try to read from FITS header
        fits_abs = None
        if drive_loc and fits_rel:
            fits_abs = str(Path(drive_loc) / fits_rel)
        elif drive_loc and file_path_rel:
            fits_abs = str(Path(drive_loc) / Path(file_path_rel).parent / "stacked.fits")

        if fits_abs:
            if "_MOSAIC_" in session_dir:
                total_exp_s = get_total_mosaic_exposure(str(Path(fits_abs).parent))
            else:
                total_exp_s = get_total_exposure(fits_abs)
    else:
        exp_per_frame = 0.0
        try:
            exp_per_frame = float(session.get("exp_time") or 0)
        except (ValueError, TypeError):
            pass
        total_exp_s = exp_per_frame * stacked

    total_exp_h = total_exp_s / 3600.0

    # 0h=0, 1h=50, 3h=80, 6h+=100, linear in between. (The former formula
    # min(100, h/6*100*(1+ln(1+h))) reached 100 from about 2h45, so every long
    # session scored the same: Dec 2026, 2h24 -> 89, 3h16 -> 100.)
    exp_score = _interp(total_exp_h, EXPOSURE_CURVE)
    details["total_exp_h"] = round(total_exp_h, 2)
    details["total_exp_s"] = total_exp_s
    details["exp_score"]   = round(exp_score, 1)

    # ── Dark match (20%) — check SkyBotResult (reuse dark match logic) ───────
    # Simple: just check if stacked_fits_path exists as proxy for full pipeline
    has_fits  = bool(session.get("stacked_fits_path"))
    dark_score = 70.0 if has_fits else 30.0  # FITS = likely processed with darks
    details["has_fits"]   = has_fits
    details["dark_score"] = dark_score

    # ── Sensor bonus — Dwarf 3 / Mini have better sensor than Dwarf 2 (10%) ──
    dwarf_type  = (session.get("dwarf_type") or "").lower()
    if "3" in dwarf_type or "mini" in dwarf_type:
        sensor_bonus = 10.0   # Dwarf 3 / Mini
    elif "2" in dwarf_type:
        sensor_bonus = 0.0    # Dwarf 2 baseline
    else:
        sensor_bonus = 5.0    # unknown — give benefit of doubt
    details["dwarf_type"]   = session.get("dwarf_type") or "unknown"
    details["sensor_bonus"] = sensor_bonus

    # ── Weighted total (sensor bonus is additive, capped at 100) ─────────────
    score_a = min(100.0, (stack_score * 0.50 +
                           exp_score   * 0.30 +
                           dark_score  * 0.20) + sensor_bonus * 0.10)

    details["stack_score"] = round(stack_score, 1)
    return round(score_a, 1), details


# ── Pass 2 — JPEG image analysis ────────────────────────────────────────────

def find_stacked_jpg(session: dict) -> Path | None:
    """
    Find the full-resolution stacked.jpg for a session.

    DwarfData.file_path is stored RELATIVE to BackupDrive.location
    and points directly to stacked.jpg
    (e.g. DWARF_RAW_TELE_M42.../stacked.jpg).
    """
    drive_loc  = session.get("drive_location")  or ""
    file_path  = session.get("dwarf_file_path") or ""
    session_dir = session.get("session_dir")    or ""

    candidates = []

    # 1. Best: drive_location / file_path (file_path IS stacked.jpg)
    if drive_loc and file_path:
        candidates.append(Path(drive_loc) / file_path)

    # 2. file_path as absolute fallback
    if file_path:
        candidates.append(Path(file_path))

    # 3. session_dir / stacked.jpg
    if session_dir:
        candidates.append(Path(session_dir) / "stacked.jpg")
    if drive_loc and session_dir:
        candidates.append(Path(drive_loc) / session_dir / "stacked.jpg")

    for p in candidates:
        try:
            if p.exists():
                return p
        except Exception:
            pass
    return None


def score_jpeg(jpg_path: Path) -> tuple[float, dict]:
    """
    Analyse stacked.jpg and return score_C in [0, 100].
    Uses only PIL — no OpenCV required.
    """
    details = {}
    try:
        from PIL import Image, ImageStat
        import statistics

        img = Image.open(jpg_path).convert("L")  # grayscale

        # Resize for speed (max 512px)
        w, h = img.size
        if max(w, h) > 512:
            scale = 512 / max(w, h)
            img   = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

        stat = ImageStat.Stat(img)
        # img.getdata() deprecated in Pillow 14 — use sorted pixel list from histogram
        pixels = [v for v, count in enumerate(img.histogram()) for _ in range(count)]

        # ── Dynamic range (40%) ───────────────────────────────────────────────
        p5  = sorted(pixels)[int(len(pixels) * 0.05)]
        p95 = sorted(pixels)[int(len(pixels) * 0.95)]
        dynamic = p95 - p5  # 0-255
        dyn_score = min(100.0, dynamic / 180.0 * 100.0)
        details["dynamic"]   = dynamic
        details["dyn_score"] = round(dyn_score, 1)

        # ── RMS contrast (40%) ────────────────────────────────────────────────
        rms = stat.stddev[0]  # std-dev of pixel values
        # Good astrophoto: rms 15-60. < 5 = underexposed/flat, > 80 = blown
        if rms < 2:
            rms_score = 0.0
        elif rms > 80:
            rms_score = max(0.0, 100.0 - (rms - 80) * 2)
        else:
            rms_score = min(100.0, rms / 40.0 * 100.0)
        details["rms"]       = round(rms, 1)
        details["rms_score"] = round(rms_score, 1)

        # ── Entropy / detail (20%) ────────────────────────────────────────────
        histogram = img.histogram()  # 256 bins
        total_px  = sum(histogram)
        entropy   = 0.0
        for count in histogram:
            if count > 0:
                p = count / total_px
                entropy -= p * math.log2(p)
        # Max entropy ~8 bits. Astrophotos typically 4-7
        entropy_score = min(100.0, max(0.0, (entropy - 2.0) / 5.0 * 100.0))
        details["entropy"]       = round(entropy, 2)
        details["entropy_score"] = round(entropy_score, 1)

        # ── Weighted total ────────────────────────────────────────────────────
        score_c = (dyn_score     * 0.40 +
                   rms_score     * 0.40 +
                   entropy_score * 0.20)
        return round(score_c, 1), details

    except ImportError:
        print(_c(YELLOW, "  ⚠ PIL not available — skipping image analysis"))
        return 0.0, {"error": "PIL not available"}
    except Exception as e:
        return 0.0, {"error": str(e)}


# ── Pass 3 — focus (star size of the stacked FITS) ───────────────────────────

# Plate scales (arcsec/px at the FITS resolution), as in api/astrometry_resolver.py
_DWARF_PS = {
    'DWARFII': 3.01, 'DWARF II': 3.01,           # D2 Tele, upscaled to 3840 px
    'DWARFIII': 2.75, 'DWARF III': 2.75, 'DWARF 3': 2.75, 'DWARF3': 2.75,
    'DWARFMINI': 4.03, 'DWARF MINI': 4.03,       # Mini Tele, 1920 px
}


def plate_scale_arcsec(hdr) -> float | None:
    """Arcsec per pixel of a Dwarf FITS header, None when it can't be told."""
    try:
        telescop = str(hdr.get('TELESCOP', '')).strip().upper()
        binning  = int(hdr.get('XBINNING', 1) or 1)
        focallen = float(hdr.get('FOCALLEN') or 0)
        xpixsz   = float(hdr.get('XPIXSZ') or 0)
        is_wide  = 0 < focallen < 50          # the Tele lenses are 100 / 150 mm
        if not is_wide:
            ps = next((v for k, v in _DWARF_PS.items() if k in telescop), None)
            if ps:
                return ps * binning if binning > 1 else ps
        if focallen > 0 and xpixsz > 0:
            return xpixsz * binning / focallen * 206.265
    except Exception:
        pass
    return None


def find_stacked_fits(session: dict) -> Path | None:
    """The session's stacked.fits on its backup drive, None for a mosaic
    (a composite: its star size isn't one focus) or when not found."""
    session_dir = session.get("session_dir") or ""
    if "_MOSAIC_" in session_dir:
        return None
    drive_loc = session.get("drive_location") or ""
    fits_rel  = session.get("stacked_fits_path") or ""
    file_rel  = session.get("dwarf_file_path") or ""
    candidates = []
    if drive_loc and fits_rel:
        candidates.append(Path(drive_loc) / fits_rel)
    if drive_loc and file_rel:
        candidates.append(Path(drive_loc) / Path(file_rel).parent / "stacked.fits")
    for p in candidates:
        try:
            if p.exists():
                return p
        except Exception:
            pass
    return None


def measure_focus(fits_path: Path) -> dict | None:
    """Median FWHM (px, arcsec) and roundness of the stars of a stacked FITS.

    Uses shape_at() / bright_stars() of extern/Dwarfium_archive_selector.py
    (second moments of the unsaturated, isolated bright stars). The measuring
    window grows with the stars: a fixed 8 px radius under-measured by 18 % a
    9.5 px FWHM on synthetic stars, 14 - 20 px is within 2 %.
    None when fewer than FOCUS_MIN_STARS stars could be measured.
    """
    import warnings
    import numpy as np
    from astropy.io import fits
    from extern.Dwarfium_archive_selector import bright_stars, shape_at

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with fits.open(str(fits_path), memmap=False) as hdul:
            hdr  = hdul[0].header
            data = hdul[0].data
    if data is None:
        return None
    data = np.asarray(data, dtype="float32")
    if data.ndim == 3:                       # colour stack: mean of the channels
        data = data.mean(axis=0) if data.shape[0] <= 4 else data.mean(axis=2)
    if data.ndim != 2:
        return None

    saturation = float(np.nanmax(data)) * 0.95
    stars = bright_stars(data, saturation=saturation, count=200, margin=36)
    if len(stars) < FOCUS_MIN_STARS:
        return None

    shapes = []
    for r, annulus in ((14, (18, 28)), (20, (24, 34))):
        shapes = [s for s in (shape_at(data, x, y, r=r, annulus=annulus) for x, y in stars) if s]
        if len(shapes) >= FOCUS_MIN_STARS and float(np.median([s[0] for s in shapes])) <= 7.0:
            break        # sharp enough for the small window, else measure again with the large one
    if len(shapes) < FOCUS_MIN_STARS:
        return None

    fwhm_px   = float(np.median([s[0] for s in shapes]))
    roundness = float(np.median([s[1] for s in shapes]))
    scale     = plate_scale_arcsec(hdr)
    return {
        "fwhm_px":     round(fwhm_px, 2),
        "fwhm_arcsec": round(fwhm_px * scale, 2) if scale else None,
        "roundness":   round(roundness, 3),
        "stars":       len(shapes),
    }


# Long integrations soften the blur penalty: a restack of many nights is wider
# (registration, mixed focus) but much deeper. Full penalty up to RELIEF_FROM_H
# hours, then shrinking as RELIEF_FROM_H / hours, never below RELIEF_MIN.
# (Dec 2026, user's 19h restack: 81 before the focus factor, 56 with it - too much.)
RELIEF_FROM_H = 6.0
RELIEF_MIN    = 0.25


def focus_factor(fwhm_arcsec: float | None, roundness: float | None,
                 total_exp_h: float = 0.0) -> float:
    """Multiplier of the quality score in (0, 1]: 1 for sharp round stars, down to
    0.4 for a FWHM of 26" and 0.2 for 40" (3h of blurred data must not outweigh
    fewer sharp ones). The penalty is relieved above RELIEF_FROM_H hours of exposure."""
    factor = _interp(fwhm_arcsec, FOCUS_CURVE) if fwhm_arcsec else 1.0
    if roundness:
        factor *= _interp(roundness, ROUNDNESS_CURVE)
    if total_exp_h > RELIEF_FROM_H:
        relief = max(RELIEF_MIN, RELIEF_FROM_H / total_exp_h)
        factor = 1.0 - (1.0 - factor) * relief
    return round(factor, 3)


def score_focus(session: dict, total_exp_h: float = 0.0) -> dict | None:
    """measure_focus() of a session + its factor, None when it can't be measured
    (no FITS, mosaic, too few stars, error): the score is then left as is."""
    fits_path = find_stacked_fits(session)
    if not fits_path:
        return None
    try:
        result = measure_focus(fits_path)
    except Exception as e:
        print(_c(YELLOW, f"  ⚠ focus not measured ({fits_path.name}): {e}"))
        return None
    if not result:
        return None
    result["factor"] = focus_factor(result["fwhm_arcsec"], result["roundness"], total_exp_h)
    return result


def _focus_cols(focus: dict | None) -> tuple:
    """(fwhm_px, fwhm_arcsec, roundness, stars, factor) for the SessionQuality upsert."""
    if not focus:
        return (None, None, None, None, None)
    return (focus["fwhm_px"], focus["fwhm_arcsec"], focus["roundness"],
            focus["stars"], focus["factor"])


# ── Report ────────────────────────────────────────────────────────────────────

def print_report(conn: sqlite3.Connection, type_filter: str | None):
    """Print quality score report."""
    # Only scored sessions, ordered by score
    query = """
        SELECT
            BackupEntry.id,
            BackupEntry.session_date,
            SessionQuality.quality_score,
            DwarfData.target,
            DwarfData.shotsStacked,
            DwarfData.exp_time,
            AstroObject.name AS object_name,
            SessionQuality.total_exp_seconds
        FROM SessionQuality
        JOIN BackupEntry ON SessionQuality.backup_entry_id = BackupEntry.id
        JOIN DwarfData   ON BackupEntry.dwarf_data_id = DwarfData.id
        LEFT JOIN AstroObject ON BackupEntry.astro_object_id = AstroObject.id
        WHERE SessionQuality.quality_score IS NOT NULL
        ORDER BY SessionQuality.quality_score DESC
    """
    rows = conn.execute(query).fetchall()

    if not rows:
        print(_c(YELLOW, "No scored sessions yet."))
        print("Run without --report to start scoring.")
        return

    # Stats
    scores  = [r[2] for r in rows]
    total   = conn.execute("SELECT COUNT(*) FROM BackupEntry WHERE dwarf_data_id IS NOT NULL").fetchone()[0]
    unscored = total - len(scores)

    buckets = {
        "⭐⭐⭐⭐⭐ Excellent  (≥80)": [s for s in scores if s >= 80],
        "⭐⭐⭐⭐   Good      (65-79)": [s for s in scores if 65 <= s < 80],
        "⭐⭐⭐     Average   (50-64)": [s for s in scores if 50 <= s < 65],
        "⭐⭐       Fair      (35-49)": [s for s in scores if 35 <= s < 50],
        "⭐         Poor     (<35)":   [s for s in scores if s < 35],
    }

    print()
    print(_c(BOLD, "═" * 72))
    print(_c(BOLD, "  🌟 Session Quality Report — Dwarfium Scope Archive"))
    print(_c(BOLD, "═" * 72))
    print(f"  Total sessions   : {_c(CYAN, total)}")
    print(f"  Scored           : {_c(CYAN, len(scores))}")
    print(f"  Unscored         : {_c(YELLOW, unscored)}")
    if scores:
        print(f"  Average score    : {_c(GREEN, f'{sum(scores)/len(scores):.1f}')}")
    print()
    print(_c(BOLD, "  Distribution:"))
    for label, bucket in buckets.items():
        bar = "█" * len(bucket) if len(bucket) <= 50 else "█" * 50 + "…"
        print(f"  {label:<30s}  {_c(GREEN, bar)}  {len(bucket)}")
    print()

    # Top 20
    print(_c(BOLD, "  Top sessions:"))
    print("  " + "─" * 68)
    for entry_id, date, score, target, stacked, exp_time, obj_name, total_exp_s in rows[:20]:
        label    = obj_name or target or "?"
        date_str = str(date)[:10] if date else "?"
        try:
            # Use stored total_exp_seconds if available (correct for RESTACK)
            if total_exp_s is not None and total_exp_s > 0:
                total_exp = f"{float(total_exp_s) / 3600:.1f}h"
            else:
                total_exp = f"{float(exp_time or 0) * (stacked or 0) / 3600:.1f}h"
        except Exception:
            total_exp = "?"
        print(f"  {_bar(score, 15)}  {score:5.1f}  {_star(score)}  "
              f"{date_str}  {label:<30s}  {total_exp}")

    print()
    print(_c(BOLD, "═" * 72))


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Session quality scorer for Dwarfium Scope Archive."
    )
    parser.add_argument("--from", dest="date_from", metavar="YYYY-MM-DD")
    parser.add_argument("--to",   dest="date_to",   metavar="YYYY-MM-DD")
    parser.add_argument("--force",     action="store_true",
                        help="Re-score already scored sessions")
    parser.add_argument("--report",    action="store_true",
                        help="Show report only, no scoring")
    parser.add_argument("--threshold", type=float, default=40.0, metavar="SCORE",
                        help="Min score_A to trigger JPEG analysis (default: 40)")
    parser.add_argument("--backup-drive-id", type=int, metavar="ID")
    parser.add_argument("--dry-run",   action="store_true")
    parser.add_argument("--db", default=str(ROOT / DB_NAME))
    args = parser.parse_args()

    db_path = Path(args.db)
    if not db_path.exists():
        print(_c(RED, f"Database not found: {db_path}"))
        sys.exit(1)

    conn = connect_db(str(db_path))
    ensure_quality_table(conn)

    if args.report:
        print_report(conn, None)
        conn.close()
        return

    sessions = get_sessions_to_score(
        conn, args.date_from, args.date_to, args.force, args.backup_drive_id
    )

    if not sessions:
        print(_c(GREEN, "✅ All sessions already scored. Use --force to re-score."))
        conn.close()
        return

    print()
    print(_c(BOLD, "🌟 Session Quality Scanner"))
    print(f"   Database  : {db_path}")
    print(f"   Sessions  : {_c(CYAN, len(sessions))} to score")
    print(f"   Threshold : {args.threshold} (Pass 2 triggered above this)")
    if args.date_from: print(f"   From      : {args.date_from}")
    if args.date_to:   print(f"   To        : {args.date_to}")
    if args.dry_run:   print(f"   Mode      : {_c(YELLOW, 'DRY RUN')}")
    print()

    if args.dry_run:
        for s in sessions:
            target = s.get("target") or Path(s.get("session_dir", "")).name
            print(f"  [{s['id']:5d}]  {str(s.get('session_date',''))[:16]}  {target}")
        conn.close()
        return

    pass1_only = pass2_done = 0

    for i, session in enumerate(sessions, 1):
        target   = session.get("target") or Path(session.get("session_dir", "")).name
        date_str = str(session.get("session_date", ""))[:16]

        score_c = None
        jpg     = None
        # Pass 1
        score_a, det_a = score_metadata(session)
        total_exp_s = det_a.get("total_exp_s", 0.0)

        if score_a < args.threshold:
            final_score = score_a
            pass1_only += 1
            tag = _c(YELLOW, f"A={score_a:5.1f}  (no image analysis)")
        else:
            # Pass 2
            jpg = find_stacked_jpg(session)
            if jpg:
                score_c, det_c = score_jpeg(jpg)
                final_score = round(score_a * 0.6 + score_c * 0.4, 1)
                pass2_done += 1
                tag = _c(GREEN, f"A={score_a:5.1f}  C={score_c:5.1f}  → {final_score:5.1f}")
            else:
                final_score = score_a
                pass1_only += 1
                tag = _c(CYAN, f"A={score_a:5.1f}  (no JPEG found)")

        # Pass 3 — focus: blur scales the score down
        focus = None
        if score_a >= args.threshold:
            focus = score_focus(session, det_a.get("total_exp_h", 0.0))
            if focus:
                final_score = round(final_score * focus["factor"], 1)
                tag += _c(CYAN, f"  FWHM={focus['fwhm_arcsec']}\"  r={focus['roundness']}  x{focus['factor']}")

        # Save
        scored_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("""
            INSERT INTO SessionQuality
                (backup_entry_id, quality_score, total_exp_seconds, score_a, score_c, scored_at,
                 focus_fwhm_px, focus_fwhm_arcsec, focus_roundness, focus_stars, focus_factor)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(backup_entry_id) DO UPDATE SET
                quality_score     = excluded.quality_score,
                total_exp_seconds = excluded.total_exp_seconds,
                score_a           = excluded.score_a,
                score_c           = excluded.score_c,
                scored_at         = excluded.scored_at,
                focus_fwhm_px     = excluded.focus_fwhm_px,
                focus_fwhm_arcsec = excluded.focus_fwhm_arcsec,
                focus_roundness   = excluded.focus_roundness,
                focus_stars       = excluded.focus_stars,
                focus_factor      = excluded.focus_factor,
                score_cleared     = 0
        """, (session["id"], final_score, total_exp_s, score_a, score_c, scored_at,
              *_focus_cols(focus)))
        conn.commit()

        print(f"  [{i:4d}/{len(sessions)}]  {date_str}  {target:<38s}  "
              f"{_bar(final_score, 10)}  {tag}")

    print()
    print(_c(BOLD, "─" * 60))
    print(f"  Pass 1 only  : {pass1_only}  (metadata score)")
    print(f"  Pass 2 done  : {pass2_done}  (+ image analysis)")
    print()
    print(f"  Run  {_c(CYAN, 'python tools/quality_scan.py --report')}  to see results.")
    print()

    conn.close()

def score_entry_ids(db_path: str, entry_ids: list, threshold: float = 40.0) -> int:
    """
    Score a specific list of BackupEntry ids.
    Reuses all existing scoring logic.
    Returns the number of sessions scored.
    """
    conn = connect_db(db_path)
    ensure_quality_table(conn)

    # Build session dicts using same query as get_sessions_to_score
    keys = ['id','session_date','session_dir','backup_drive_id',
            'quality_score','shotsStacked','shotsToTake','exp_time',
            'target','thumbnail_path','stacked_fits_path',
            'dwarf_file_path','drive_location','drive_astro_dir',
            'dwarf_type','stacked_fits_path2']

    scored = 0
    reachable = _reachable_folders()
    print(f"quality scoring for: {entry_ids}")
    for eid in entry_ids:
        rows = conn.execute("""
            SELECT BackupEntry.id, BackupEntry.session_date,
                   BackupEntry.session_dir, BackupEntry.backup_drive_id,
                   SessionQuality.quality_score,
                   DwarfData.shotsStacked, DwarfData.shotsToTake,
                   DwarfData.exp_time, DwarfData.target,
                   DwarfData.thumbnail_path, DwarfData.stacked_fits_path,
                   DwarfData.file_path, BackupDrive.location,
                   BackupDrive.astronomy_dir, Dwarf.type,
                   DwarfData.stacked_fits_path
            FROM BackupEntry
            JOIN DwarfData   ON BackupEntry.dwarf_data_id  = DwarfData.id
            JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
            LEFT JOIN Dwarf  ON BackupEntry.dwarf_id = Dwarf.id
            LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
            WHERE BackupEntry.id = ?
        """, (eid,)).fetchall()

        for r in rows:
            session = dict(zip(keys, r))
            if not reachable(session["drive_location"] or ""):
                continue     # without its images the score would be wrong: the current one kept
            score_a, det_a = score_metadata(session)
            total_exp_s = det_a.get("total_exp_s", 0.0)
            score_c = None
            jpg = find_stacked_jpg(session)
            if score_a >= threshold and jpg:
                score_c, _ = score_jpeg(jpg)
                final = round(score_a * 0.6 + score_c * 0.4, 1)
            else:
                final = score_a

            focus = score_focus(session, det_a.get("total_exp_h", 0.0)) if score_a >= threshold else None
            if focus:
                final = round(final * focus["factor"], 1)

            scored_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            conn.execute("""
                INSERT INTO SessionQuality
                    (backup_entry_id, quality_score, total_exp_seconds,
                     score_a, score_c, scored_at,
                     focus_fwhm_px, focus_fwhm_arcsec, focus_roundness, focus_stars, focus_factor)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(backup_entry_id) DO UPDATE SET
                    quality_score=excluded.quality_score,
                    total_exp_seconds=excluded.total_exp_seconds,
                    score_a=excluded.score_a,
                    score_c=excluded.score_c,
                    scored_at=excluded.scored_at,
                    focus_fwhm_px=excluded.focus_fwhm_px,
                    focus_fwhm_arcsec=excluded.focus_fwhm_arcsec,
                    focus_roundness=excluded.focus_roundness,
                    focus_stars=excluded.focus_stars,
                    focus_factor=excluded.focus_factor,
                    score_cleared=0
            """, (eid, final, total_exp_s, score_a, score_c, scored_at, *_focus_cols(focus)))
            conn.commit()
            scored += 1

    print(f"done : {scored}")
    conn.close()
    return scored

def _reachable_folders():
    """A function telling whether a folder can be read, asked once per folder:
    a disconnected network drive isn't waited for (about 20 s in Windows)."""
    from api.drive_access import network_drive_offline
    known = {}

    def reachable(path):
        if path not in known:
            known[path] = not network_drive_offline(path) and os.path.isdir(path)
        return known[path]
    return reachable


def backup_session_folder(location, astro_dir, session_dir, file_path) -> str | None:
    """The session's folder on its backup drive, None when not found.
    DwarfData.file_path first (relative to the drive's location, e.g.
    "DATA_OBJECTS\\M 31\\DWARF_RAW_TELE_...\\stacked.jpg"), else
    session_dir under the drive's Astronomy root (normal, RESTACKED,
    STARTRAILS)."""
    if not location:
        return None
    if file_path:
        candidate = os.path.join(location, os.path.dirname(file_path))
        if os.path.isdir(candidate):
            return candidate
    if session_dir:
        root = os.path.join(location, astro_dir) if astro_dir else location
        for candidate in (
            os.path.join(root, session_dir),
            os.path.join(root, "RESTACKED", session_dir),
            os.path.join(root, "STARTRAILS", session_dir),
        ):
            if os.path.isdir(candidate):
                return candidate
    return None


def scan_folder_sizes(db_path: str, entry_ids: list | None = None,
                      backup_drive_id: int | None = None,
                      force: bool = False,
                      progress_callback=None) -> int:
    """
    Compute and store the on-disk folder size for BackupEntry sessions.

    Walks each session directory and stores the total in
    SessionQuality.folder_size_bytes.  Only sessions whose
    folder_size_bytes IS NULL are processed unless force=True.

    entry_ids        : restrict to a specific list of BackupEntry.id
    backup_drive_id  : restrict to a specific drive
    force            : re-measure even if already stored
    progress_callback: optional callable(current_dir, done, total)

    Returns the number of sessions measured.
    """
    conn = connect_db(db_path)
    ensure_quality_table(conn)

    # Build the candidate list
    query = """
        SELECT
            BackupEntry.id,
            BackupEntry.session_dir,
            BackupDrive.location,
            BackupDrive.astronomy_dir,
            SessionQuality.folder_size_bytes,
            DwarfData.file_path
        FROM BackupEntry
        JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
        JOIN DwarfData   ON BackupEntry.dwarf_data_id   = DwarfData.id
        LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
        WHERE BackupEntry.dwarf_data_id IS NOT NULL
    """
    params: list = []

    if not force:
        query += " AND (SessionQuality.folder_size_bytes IS NULL)"
    if backup_drive_id:
        query += " AND BackupEntry.backup_drive_id = ?"
        params.append(backup_drive_id)
    if entry_ids:
        placeholders = ",".join("?" * len(entry_ids))
        query += f" AND BackupEntry.id IN ({placeholders})"
        params.extend(entry_ids)

    rows = conn.execute(query, params).fetchall()
    reachable = _reachable_folders()
    rows = [r for r in rows if r[2] and reachable(r[2])]     # not a disconnected drive's
    total   = len(rows)
    measured = 0

    for done, (eid, session_dir, location, astro_dir, _, file_path) in enumerate(rows, 1):

        root = os.path.join(location, astro_dir) if astro_dir else location
        folder = backup_session_folder(location, astro_dir, session_dir, file_path)

        if progress_callback:
            try:
                progress_callback(os.path.basename(session_dir), done, total)
            except Exception:
                pass

        if not folder:
            print(f"[scan_folder_sizes] not found: {session_dir!r} | file_path={file_path!r} | root={root!r}")
            continue

        try:
            size_bytes = get_directory_size(folder)
        except Exception as e:
            print(f"[scan_folder_sizes] {folder}: {e}")
            continue

        sized_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("""
            INSERT INTO SessionQuality
                (backup_entry_id, scored_at, folder_size_bytes, folder_sized_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(backup_entry_id) DO UPDATE SET
                folder_size_bytes = excluded.folder_size_bytes,
                folder_sized_at   = excluded.folder_sized_at
        """, (eid, sized_at, size_bytes, sized_at))
        conn.commit()
        measured += 1

    conn.close()
    return measured


def get_sessions_with_sizes(db_path: str,
                             backup_drive_id: int | None = None,
                             dwarf_id:        int | None = None,
                             order_by:        str = "size",   # "size" | "date"
                             limit:           int = 50) -> list[dict]:
    """
    Return sessions with their folder sizes for the Report page.

    order_by="size" → biggest first
    order_by="date" → most recent first

    Each row dict:
        backup_entry_id, session_dir, session_date, object_name,
        dwarf_name, drive_name, drive_location, folder_size_bytes,
        folder_size_str, quality_score
    """
    from api.dwarf_backup_fct import format_size

    conn = connect_db(db_path)
    ensure_quality_table(conn)

    order_clause = (
        "SessionQuality.folder_size_bytes DESC NULLS LAST"
        if order_by == "size"
        else "BackupEntry.session_date DESC"
    )

    query = f"""
        SELECT
            BackupEntry.id                      AS backup_entry_id,
            BackupEntry.session_dir             AS session_dir,
            BackupEntry.session_date            AS session_date,
            COALESCE(
                NULLIF(TRIM(AstroObject.description), ''),
                NULLIF(TRIM(AstroObject.name), ''),
                NULLIF(TRIM(DwarfData.target), ''),
                '?')                                AS object_name,
            Dwarf.name                          AS dwarf_name,
            BackupDrive.name                    AS drive_name,
            BackupDrive.location                AS drive_location,
            BackupDrive.astronomy_dir           AS drive_astro_dir,
            BackupEntry.backup_drive_id         AS backup_drive_id,
            BackupEntry.dwarf_id                AS dwarf_id,
            (SELECT DwarfEntry.id FROM DwarfEntry
             WHERE DwarfEntry.session_dir = BackupEntry.session_dir
               AND DwarfEntry.dwarf_id    = BackupEntry.dwarf_id
             LIMIT 1)                           AS dwarf_entry_id,
            SessionQuality.folder_size_bytes    AS folder_size_bytes,
            SessionQuality.quality_score        AS quality_score,
            SessionQuality.dwarf_size_bytes          AS dwarf_size_bytes,
            SessionQuality.dwarf_size_no_fits_bytes  AS dwarf_size_no_fits_bytes,
            DwarfData.exp_time                  AS exp_time,
            DwarfData.shotsStacked              AS shots_stacked,
            DwarfData.ircut                     AS ir_filter,
            DwarfData.file_path                 AS file_path
        FROM BackupEntry
        JOIN DwarfData    ON BackupEntry.dwarf_data_id  = DwarfData.id
        JOIN BackupDrive  ON BackupEntry.backup_drive_id = BackupDrive.id
        LEFT JOIN Dwarf        ON BackupEntry.dwarf_id        = Dwarf.id
        LEFT JOIN AstroObject  ON BackupEntry.astro_object_id = AstroObject.id
        LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
        WHERE BackupEntry.dwarf_data_id IS NOT NULL
    """
    params: list = []
    if backup_drive_id:
        query += " AND BackupEntry.backup_drive_id = ?"
        params.append(backup_drive_id)
    if dwarf_id:
        query += " AND BackupEntry.dwarf_id = ?"
        params.append(dwarf_id)

    query += f" ORDER BY {order_clause} LIMIT ?"
    params.append(limit)

    cursor = conn.execute(query, params)
    cols   = [d[0] for d in cursor.description]
    rows   = [dict(zip(cols, r)) for r in cursor.fetchall()]
    conn.close()

    reachable = _reachable_folders()
    for r in rows:
        # Its drive reachable but the session's folder gone (moved, or put
        # back on another drive - user-seen Oct 2026: an old entry still
        # listed): the drive needs analyzing again
        location = r.get("drive_location")
        r["backup_missing"] = bool(
            location and reachable(location)
            and backup_session_folder(location, r.get("drive_astro_dir"), r.get("session_dir"), r.get("file_path")) is None
        )
        sz = r.get("folder_size_bytes")
        r["folder_size_str"] = format_size(sz) if sz else "—"
        dsz = r.get("dwarf_size_bytes")
        r["dwarf_size_str"] = format_size(dsz) if dsz else "—"
        nfsz = r.get("dwarf_size_no_fits_bytes")
        r["dwarf_size_no_fits_str"] = format_size(nfsz) if nfsz else "—"

    return rows


def scan_dwarf_session_sizes(db_path: str,
                              backup_drive_id: int | None = None,
                              dwarf_id:        int | None = None,
                              force:           bool = False,
                              progress_callback=None,
                              entry_ids:       list | None = None) -> int:
    """
    For each BackupEntry session that also exists on a Dwarf local copy,
    measure:
      - dwarf_size_bytes        : total folder size on the local Dwarf copy
      - dwarf_size_no_fits_bytes: size after cleanup_fits (raw FITS removed)

    Only sessions where dwarf_size_bytes IS NULL are processed unless force=True.
    Returns the number of sessions measured.
    """
    from api.dwarf_backup_db_api import get_dwarf_detail, get_session_present_in_Dwarf
    from api.dwarf_backup_fct   import get_local_dwarf_dir

    conn = connect_db(db_path)
    ensure_quality_table(conn)

    # Add new columns if this is a pre-v14 DB
    for col, coltype in [
        ("dwarf_size_bytes",        "INTEGER"),
        ("dwarf_size_no_fits_bytes","INTEGER"),
        ("dwarf_sized_at",          "TEXT"),
    ]:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(SessionQuality)").fetchall()]
        if col not in cols:
            conn.execute(f"ALTER TABLE SessionQuality ADD COLUMN {col} {coltype}")
            conn.commit()

    query = """
        SELECT
            BackupEntry.id,
            BackupEntry.session_dir,
            BackupEntry.dwarf_id       AS b_dwarf_id,
            BackupDrive.location,
            BackupDrive.astronomy_dir,
            SessionQuality.dwarf_size_bytes
        FROM BackupEntry
        JOIN BackupDrive ON BackupEntry.backup_drive_id = BackupDrive.id
        LEFT JOIN SessionQuality ON BackupEntry.id = SessionQuality.backup_entry_id
        WHERE BackupEntry.dwarf_data_id IS NOT NULL
    """
    params: list = []
    if not force:
        query += " AND (SessionQuality.dwarf_size_bytes IS NULL)"
    if backup_drive_id:
        query += " AND BackupEntry.backup_drive_id = ?"
        params.append(backup_drive_id)
    if dwarf_id:
        query += " AND BackupEntry.dwarf_id = ?"
        params.append(dwarf_id)
    if entry_ids:
        placeholders = ",".join("?" * len(entry_ids))
        query += f" AND BackupEntry.id IN ({placeholders})"
        params.extend(entry_ids)

    rows = conn.execute(query, params).fetchall()
    total    = len(rows)
    measured = 0
    reachable = _reachable_folders()

    for done, (eid, session_dir, b_dwarf_id, location, astro_dir, _) in enumerate(rows, 1):
        if not session_dir:
            continue

        if progress_callback:
            try:
                progress_callback(os.path.basename(session_dir), done, total)
            except Exception:
                pass

        folder = None
        # check if Dwarf is connected
        if b_dwarf_id:
            row = get_dwarf_detail(conn, b_dwarf_id)
            if row:
                dwarf_astroDir = row[2] or ""

                if dwarf_astroDir and reachable(dwarf_astroDir):

                    for candidate in [
                        os.path.join(dwarf_astroDir, session_dir),
                        os.path.join(dwarf_astroDir, "RESTACKED", session_dir),
                        os.path.join(dwarf_astroDir, "STARTRAILS", session_dir),
                    ]:
                        if os.path.isdir(candidate):
                            folder = candidate
                            break

        if not folder:

            # Resolve the Dwarf local folder
            dwarf_row = get_session_present_in_Dwarf(conn, session_dir)
            if not dwarf_row:
                continue

            d_dwarf_id = dwarf_row[0]
            local_dwarf_root = get_local_dwarf_dir(conn, d_dwarf_id)

            # Probe normal, RESTACKED and STARTRAILS sub-paths
            folder = None
            for candidate in [
                os.path.join(local_dwarf_root, session_dir),
                os.path.join(local_dwarf_root, "RESTACKED", session_dir),
                os.path.join(local_dwarf_root, "STARTRAILS", session_dir),
            ]:
                if os.path.isdir(candidate):
                    folder = candidate
                    break

        if not folder:
            continue

        try:
            print(f"[scan_dwarf_sizes] {folder}")
            total_size   = get_directory_size(folder)
            fits_size    = get_fits_raw_size(folder)
            no_fits_size = total_size - fits_size
        except Exception as e:
            print(f"[scan_dwarf_sizes] {folder}: {e}")
            continue

        sized_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        # The same Dwarf folder for every backup copy of the session (user-
        # seen Oct 2026: two copies, one with an old measure from before its
        # FITS were cleaned)
        copies = [r[0] for r in conn.execute(
            "SELECT id FROM BackupEntry WHERE session_dir = ? AND dwarf_id IS ?",
            (session_dir, b_dwarf_id),
        ).fetchall()] or [eid]
        for copy_id in copies:
            conn.execute("""
                INSERT INTO SessionQuality
                    (backup_entry_id, scored_at, dwarf_size_bytes, dwarf_size_no_fits_bytes, dwarf_sized_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(backup_entry_id) DO UPDATE SET
                    dwarf_size_bytes         = excluded.dwarf_size_bytes,
                    dwarf_size_no_fits_bytes = excluded.dwarf_size_no_fits_bytes,
                    dwarf_sized_at           = excluded.dwarf_sized_at
            """, (copy_id, sized_at, total_size, no_fits_size, sized_at))
        conn.commit()
        measured += 1

    conn.close()
    return measured


if __name__ == "__main__":
    main()