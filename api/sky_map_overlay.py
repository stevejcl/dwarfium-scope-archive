"""
api/sky_map_overlay.py - a session's image placed on the Sky Map (Aladin Lite).

The plate solving is made on the stacked FITS (else on the JPG); the map shows
the JPG. This turns the stored solution (SessionWCS) into the one of the JPG:
its size, and its row order. No plate solving here.
"""
import math
import os

from api.drive_access import network_drive_offline, path_isfile
from api.dwarf_backup_fct import win_long_path


_KEYS = ('crval1', 'crval2', 'crpix1', 'crpix2', 'cd1_1', 'cd1_2', 'cd2_1', 'cd2_2')
_aligned = {}      # (jpg, fits, their dates) -> _align()'s answer


def solved_size(row, fits_size=None):
    """(width, height) of the image that was solved, None when unknown.
    ASTAP's reference pixel is the image centre; else the FITS header's size."""
    if row.get('solver') == 'astap' and row.get('crpix1') and row.get('crpix2'):
        return round(2 * row['crpix1'] - 1), round(2 * row['crpix2'] - 1)
    return fits_size


def _fits_size(path):
    try:
        from astropy.io import fits
        with fits.open(win_long_path(path)) as hdul:
            for hdu in hdul:
                # Some RESTACKED FITS of 2025 are empty (20x6 pixels)
                if hdu.header.get('NAXIS', 0) >= 2 and min(hdu.header['NAXIS1'], hdu.header['NAXIS2']) > 100:
                    return hdu.header['NAXIS1'], hdu.header['NAXIS2']
    except Exception as e:
        print(f'[sky_map] {path}: {e}')
    return None


def _stars(img, count=300):
    """(x, y) of the brightest stars of a 2D array, pixels from 0."""
    import numpy as np
    from scipy import ndimage as nd
    img = np.nan_to_num(img.astype('f4'))
    small = nd.median_filter(img[::8, ::8], 9)
    back = nd.zoom(small, 8, order=1)[:img.shape[0], :img.shape[1]]
    back = np.pad(back, ((0, img.shape[0] - back.shape[0]), (0, img.shape[1] - back.shape[1])), 'edge')
    s = nd.gaussian_filter(img - back, 1.5)
    noise = 1.4826 * np.median(np.abs(s[::4, ::4] - np.median(s[::4, ::4]))) or 1e-6
    y, x = np.nonzero((s == nd.maximum_filter(s, 21)) & (s > 6 * noise))
    keep = (x > 12) & (y > 12) & (x < img.shape[1] - 12) & (y < img.shape[0] - 12)
    y, x = y[keep], x[keep]
    order = np.argsort(-s[y, x])[:count]
    yy, xx = np.mgrid[-4:5, -4:5]
    out = []
    for cy, cx in zip(y[order], x[order]):
        b = s[cy - 4:cy + 5, cx - 4:cx + 5]
        b = b - b.min()
        out.append((cx + (xx * b).sum() / b.sum(), cy + (yy * b).sum() / b.sum()))
    return np.array(out)


def _match(src, dst):
    """2x3 matrix taking the points src to dst (cropped, resized, rotated or
    mirrored image), None when not enough stars agree."""
    import numpy as np
    import astroalign
    from scipy.spatial import cKDTree
    if len(src) < 8 or len(dst) < 8:
        return None
    tree, best = cKDTree(dst), None
    # The brightest of the whole FITS; then of its parts, for a small crop
    lo, size = src.min(0), np.ptp(src, 0)
    sets = [src[:50], src[:120]]
    for fx in (0.25, 0, 0.5):
        for fy in (0.25, 0, 0.5):
            a = lo + size * [fx, fy]
            sets.append(src[((src >= a) & (src <= a + size / 2)).all(1)][:50])
    for some in sets:
        if best or len(some) < 8:
            continue
        for mirror in (1, -1):
            try:
                t, _ = astroalign.find_transform(some * [1, mirror], dst[:len(some)], max_control_points=50)
            except Exception:                # astroalign: no match found
                continue
            guess, m = t(src * [1, mirror]), None
            for limit in (6, 3, 3):          # refined on all the stars that agree
                dist, near = tree.query(guess)
                ok = dist < limit
                if ok.sum() < 8:
                    break
                a = np.c_[src[ok], np.ones(ok.sum())]
                m = np.linalg.lstsq(a, dst[near[ok]], rcond=None)[0].T
                guess = np.c_[src, np.ones(len(src))] @ m.T
            else:
                if best is None or ok.sum() > best[0]:
                    best = (int(ok.sum()), m)
                break
    # Stars of src falling in dst: a third at least must be there
    if best:
        g = np.c_[src, np.ones(len(src))] @ best[1].T
        lo, hi = dst.min(0), dst.max(0)
        inside = ((g > lo) & (g < hi)).all(1).sum()
        if best[0] >= max(8, 0.25 * min(inside, len(dst))):
            return best[1]
    return None


def _align(fits_path, jpg_path):
    """2x3 matrix: a pixel of the FITS (from 1, first row of the file = 1) to
    the JPG's (from 1, from the top), found with the stars. None when it fails."""
    import numpy as np
    from astropy.io import fits
    from PIL import Image
    try:
        key = (jpg_path, os.path.getmtime(win_long_path(jpg_path)), fits_path, os.path.getmtime(win_long_path(fits_path)))
        if key in _aligned:
            return _aligned[key]
        with fits.open(win_long_path(fits_path)) as hdul:
            data = next(h for h in hdul if h.header.get('NAXIS', 0) >= 2).data
            a = np.asarray(data[1] if data.ndim == 3 and data.shape[0] >= 3 else data[0] if data.ndim == 3 else data, 'f4')
        with Image.open(win_long_path(jpg_path)) as im:
            b = np.asarray(im.convert('L'), 'f4')

        def reduced(img):                    # large mosaics: enough at half size or less
            k = -(-max(img.shape) // 4500)
            h, w = img.shape[0] // k * k, img.shape[1] // k * k
            return img[:h, :w].reshape(h // k, k, w // k, k).mean((1, 3)) if k > 1 else img, k
        (a, ka), (b, kb) = reduced(a), reduced(b)
        m = _match(_stars(a), _stars(b))
        if m is not None:                    # to full size pixels, counted from 1
            lin = m[:, :2] * kb / ka
            m = np.c_[lin, (m[:, 2] + 0.5) * kb + 0.5 - (m[:, :2] @ [0.5, 0.5]) * kb - lin @ [0.5, 0.5]]
        _aligned[key] = m
        return m
    except Exception as e:
        print(f'[sky_map] {jpg_path}: {e}')
        return None


def aligned_wcs(row, matrix, jpg):
    """The WCS keywords of the JPG (like jpg_wcs) from _align()'s matrix."""
    import numpy as np
    lin, shift = matrix[:, :2], matrix[:, 2]
    cd = np.array([[row['cd1_1'], row['cd1_2']], [row['cd2_1'], row['cd2_2']]]) @ np.linalg.inv(lin)
    x, y = lin @ [row['crpix1'], row['crpix2']] + shift
    return _keywords(row, jpg, float(x), float(jpg[1] + 1 - y), [[float(r[0]), float(-r[1])] for r in cd])


def _keywords(row, jpg, x, y, cd):
    return {
        'NAXIS': 2, 'NAXIS1': jpg[0], 'NAXIS2': jpg[1],
        'CTYPE1': 'RA---TAN', 'CTYPE2': 'DEC--TAN', 'CUNIT1': 'deg', 'CUNIT2': 'deg',
        'CRVAL1': row['crval1'], 'CRVAL2': row['crval2'], 'CRPIX1': x, 'CRPIX2': y,
        'CD1_1': cd[0][0], 'CD1_2': cd[0][1], 'CD2_1': cd[1][0], 'CD2_2': cd[1][1],
    }


def image_size(path):
    """(width, height) of an image file, None when it can't be read."""
    from PIL import Image
    try:
        with Image.open(win_long_path(path)) as im:
            return im.size
    except Exception:
        return None


def footprint(row, size=None):
    """The 4 corners [ra, dec] of the solved image then its centre, exact near
    the poles and at any angle; None without the image's size (solved_size(),
    else the one given). The centre is not CRVAL: Nova puts that anywhere."""
    size = solved_size(row, size)
    if not size or any(row.get(k) is None for k in _KEYS):
        return None
    w, h = size
    ra0, dec0 = math.radians(row['crval1']), math.radians(row['crval2'])
    out = []
    for px, py in ((0.5, 0.5), (w + 0.5, 0.5), (w + 0.5, h + 0.5), (0.5, h + 0.5),
                   ((w + 1) / 2, (h + 1) / 2)):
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
    if any(row.get(k) is None for k in _KEYS):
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
    return _keywords(row, jpg, (x - 0.5) * fx + 0.5, (y - 0.5) * fy + 0.5,
                     [[cd[0][0] / fx, cd[0][1] / fy], [cd[1][0] / fx, cd[1][1] / fy]])


def _session_paths(conn, entry_type, entry_id):
    """(drive, image, stacked FITS) of a session as stored, None if unknown."""
    if entry_type == 'backup':
        return conn.execute("""SELECT bd.location, dd.file_path, dd.stacked_fits_path FROM BackupEntry be
                            JOIN DwarfData dd ON be.dwarf_data_id = dd.id
                            JOIN BackupDrive bd ON be.backup_drive_id = bd.id WHERE be.id = ?""", (entry_id,)).fetchone()
    return conn.execute("""SELECT COALESCE(md.location, ''), ms.jpeg_path, ms.stacked_fits_path FROM ManualSessionEntry me
                            JOIN ManualSession ms ON me.manual_session_id = ms.id
                            LEFT JOIN ManualSessionDrive md ON me.manual_session_drive = md.id WHERE me.id = ?""", (entry_id,)).fetchone()


def session_image(conn, entry_type, entry_id):
    """Path of a session's image, None when it is not there."""
    p = _session_paths(conn, entry_type, entry_id)
    path = os.path.join(p[0] or '', p[1]) if p and p[1] else None
    return path if path and path_isfile(path) else None


def overlay(conn, entry_type, entry_id):
    """{'ok': True, 'wcs': {...}} of a session's image, or {'ok': False, 'reason'}:
    'not_solved' (or a raw mosaic, solved tile by tile), 'offline', 'no_image',
    'framing'."""
    cols = ('solver',) + _KEYS
    r = conn.execute(f"SELECT {', '.join(cols)} FROM SessionWCS "
                     "WHERE entry_type = ? AND entry_id = ? AND panel_num = 0", (entry_type, entry_id)).fetchone()
    if not r or r[3] is None:
        return {'ok': False, 'reason': 'not_solved'}
    row = dict(zip(cols, r))
    p = _session_paths(conn, entry_type, entry_id)
    jpg_path = os.path.join(p[0] or '', p[1]) if p and p[1] else None
    if jpg_path and network_drive_offline(jpg_path):
        return {'ok': False, 'reason': 'offline', 'detail': p[0] or jpg_path}
    jpg = image_size(jpg_path) if jpg_path and path_isfile(jpg_path) else None
    if not jpg:
        return {'ok': False, 'reason': 'no_image', 'detail': jpg_path}
    fits_path = os.path.join(p[0] or '', p[2]) if p[2] else None
    if fits_path and not path_isfile(fits_path):
        fits_path = None
    fits_size = _fits_size(fits_path) if fits_path else None
    solved = solved_size(row, fits_size) or jpg
    if fits_size and solved not in (fits_size, jpg) and solved[0] < fits_size[0] and solved[1] < fits_size[1]:
        # Solved on the centre of the FITS only (astrometry_scan --crop)
        row['crpix1'] += int((fits_size[0] - solved[0]) / 2)
        row['crpix2'] += int((fits_size[1] - solved[1]) / 2)
        solved = fits_size
    wcs = jpg_wcs(row, solved, jpg)
    # An image cropped, turned or processed elsewhere (always possible for a
    # manual session): placed with its stars, found in the solved FITS
    if fits_size == solved and (wcs is None or (entry_type == 'manual' and None not in row.values())):
        m = _align(fits_path, jpg_path) if None not in row.values() else None
        if m is not None:
            wcs = aligned_wcs(row, m, jpg)
    if wcs:
        return {'ok': True, 'wcs': wcs}
    return {'ok': False, 'reason': 'framing', 'detail': f'{jpg[0]}x{jpg[1]} / {solved[0]}x{solved[1]}'}
