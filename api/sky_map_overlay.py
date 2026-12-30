"""
api/sky_map_overlay.py - a session's image placed on the Sky Map (Aladin Lite).

The plate solving is made on the stacked FITS (else on the JPG); the map shows
the JPG. This turns the stored solution (SessionWCS) into the one of the JPG:
its size, and its row order. No plate solving here.
"""
import math
import os

from api.drive_access import path_isfile
from api.dwarf_backup_fct import win_long_path


def solved_size(row, fits_path=None):
    """(width, height) of the image that was solved, None when unknown.
    ASTAP's reference pixel is the image centre; else the FITS header."""
    if row.get('solver') == 'astap' and row.get('crpix1') and row.get('crpix2'):
        return round(2 * row['crpix1'] - 1), round(2 * row['crpix2'] - 1)
    if fits_path and path_isfile(fits_path):
        try:
            from astropy.io import fits
            hdr = fits.getheader(win_long_path(fits_path))
            return hdr['NAXIS1'], hdr['NAXIS2']
        except Exception as e:
            print(f'[sky_map] {fits_path}: {e}')
    return None


def footprint(row, size=None):
    """The 4 corners [ra, dec] of the solved image, exact near the poles and at
    any angle (the size: solved_size() when not given), None without it."""
    keys = ('crval1', 'crval2', 'crpix1', 'crpix2', 'cd1_1', 'cd1_2', 'cd2_1', 'cd2_2')
    size = size or solved_size(row)
    if not size or any(row.get(k) is None for k in keys):
        return None
    w, h = size
    ra0, dec0 = math.radians(row['crval1']), math.radians(row['crval2'])
    out = []
    for px, py in ((0.5, 0.5), (w + 0.5, 0.5), (w + 0.5, h + 0.5), (0.5, h + 0.5)):
        dx, dy = px - row['crpix1'], py - row['crpix2']
        x = math.radians(row['cd1_1'] * dx + row['cd1_2'] * dy)      # tangent plane
        y = math.radians(row['cd2_1'] * dx + row['cd2_2'] * dy)
        den = math.cos(dec0) - y * math.sin(dec0)
        ra = ra0 + math.atan2(x, den)
        dec = math.atan2(math.sin(dec0) + y * math.cos(dec0), math.hypot(x, den))
        out.append([math.degrees(ra) % 360, math.degrees(dec)])
    return out


def jpg_wcs(row, solved, jpg):
    """The WCS keywords of the JPG as Aladin Lite wants them (first row at the
    bottom), None when the image can't be placed.
    row: crval1, crval2, crpix1, crpix2, cd1_1... ; solved, jpg: (width, height)."""
    keys = ('crval1', 'crval2', 'crpix1', 'crpix2', 'cd1_1', 'cd1_2', 'cd2_1', 'cd2_2')
    if any(row.get(k) is None for k in keys):
        return None
    sw, sh = solved
    jw, jh = jpg
    if abs((sw / sh) / (jw / jh) - 1) > 0.02:      # not the same framing
        return None
    x, y = row['crpix1'], row['crpix2']
    cd = [[row['cd1_1'], row['cd1_2']], [row['cd2_1'], row['cd2_2']]]
    # The sky seen from below has a negative determinant when the first row is
    # at the bottom. Positive: the Dwarf's FITS, its first row at the top.
    if cd[0][0] * cd[1][1] - cd[0][1] * cd[1][0] > 0:
        y = sh + 1 - y
        cd = [[cd[0][0], -cd[0][1]], [cd[1][0], -cd[1][1]]]
    fx, fy = jw / sw, jh / sh
    return {
        'NAXIS': 2, 'NAXIS1': jw, 'NAXIS2': jh,
        'CTYPE1': 'RA---TAN', 'CTYPE2': 'DEC--TAN', 'CUNIT1': 'deg', 'CUNIT2': 'deg',
        'CRVAL1': row['crval1'], 'CRVAL2': row['crval2'],
        'CRPIX1': (x - 0.5) * fx + 0.5, 'CRPIX2': (y - 0.5) * fy + 0.5,
        'CD1_1': cd[0][0] / fx, 'CD1_2': cd[0][1] / fy,
        'CD2_1': cd[1][0] / fx, 'CD2_2': cd[1][1] / fy,
    }


def overlay(conn, entry_type, entry_id):
    """{'ok': True, 'wcs': {...}} of a session's image, or {'ok': False, 'reason'}:
    'not_solved' (or a raw mosaic, solved tile by tile), 'no_image', 'framing'."""
    cols = ('solver', 'crval1', 'crval2', 'crpix1', 'crpix2', 'cd1_1', 'cd1_2', 'cd2_1', 'cd2_2')
    r = conn.execute(f"SELECT {', '.join(cols)} FROM SessionWCS "
                     "WHERE entry_type = ? AND entry_id = ? AND panel_num = 0", (entry_type, entry_id)).fetchone()
    if not r or r[3] is None:
        return {'ok': False, 'reason': 'not_solved'}
    row = dict(zip(cols, r))
    if entry_type == 'backup':
        p = conn.execute("""SELECT bd.location, dd.file_path, dd.stacked_fits_path FROM BackupEntry be
                            JOIN DwarfData dd ON be.dwarf_data_id = dd.id
                            JOIN BackupDrive bd ON be.backup_drive_id = bd.id WHERE be.id = ?""", (entry_id,)).fetchone()
    else:
        p = conn.execute("""SELECT COALESCE(md.location, ''), ms.jpeg_path, ms.stacked_fits_path FROM ManualSessionEntry me
                            JOIN ManualSession ms ON me.manual_session_id = ms.id
                            LEFT JOIN ManualSessionDrive md ON me.manual_session_drive = md.id WHERE me.id = ?""", (entry_id,)).fetchone()
    jpg_path = os.path.join(p[0] or '', p[1]) if p and p[1] else None
    if not jpg_path or not path_isfile(jpg_path):
        return {'ok': False, 'reason': 'no_image'}
    from PIL import Image
    with Image.open(win_long_path(jpg_path)) as im:
        jpg = im.size
    fits_path = os.path.join(p[0] or '', p[2]) if p[2] else None
    wcs = jpg_wcs(row, solved_size(row, fits_path) or jpg, jpg)
    return {'ok': True, 'wcs': wcs} if wcs else {'ok': False, 'reason': 'framing'}
