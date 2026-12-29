"""Masken für eine Fotoserie vom Drehteller, ohne KI.

Die Kamera steht fest, nur das Objekt dreht sich. Deshalb verrät der Vergleich der Bilder
untereinander, wo das Objekt steht:

1. Aus allen Bildern entsteht ein Medianbild. Wo einzelne Bilder davon abweichen, bewegt sich etwas.
2. Diese Zone wird zeilenweise aus dem Hintergrund links und rechts davon aufgefüllt. Das ergibt
   ein Bild des leeren Tellers. Liegt im Ordner ein echtes Foto des leeren Tellers (leerbild.jpg),
   wird stattdessen dieses verwendet. Das ist nötig für Objekte, die aus jeder Richtung gleich aussehen.
3. Zum Objekt gehört, was sich vom leeren Teller unterscheidet. Stellen, die nur etwas dunkler sind
   und dieselbe Farbe haben, gelten als Schatten.

Die Maske liegt als <Fotoname>.mask.png neben dem Foto: Objekt weiß, Rest schwarz, gleiche Größe.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from texte import tr

EMPTY = "leerbild.jpg"
SUFFIX = ".mask.png"
SAMPLES = 36          # So viele Bilder der Serie bestimmen höchstens den Hintergrund.
MOVING = 30           # Ab dieser Abweichung vom Medianbild (0 bis 255) bewegt sich etwas.
DIFFERENT = 26        # Ab dieser Abweichung vom leeren Teller gehört ein Pixel zum Objekt.


class MaskError(Exception):
    pass


def photos(folder):
    return sorted(file for file in Path(folder).iterdir()
                  if file.suffix.lower() in (".jpg", ".jpeg") and file.name.lower() != EMPTY)


def load(file, size):
    """Bild in der gewünschten Größe als Zahlenfeld."""
    with Image.open(file) as image:
        image.draft("RGB", size)
        return np.asarray(image.convert("RGB").resize(size, Image.BILINEAR), dtype=np.float32)


def picture(mask):
    return Image.fromarray(mask.astype(np.uint8) * 255)


def morph(mask, size, grow):
    """Lässt die Fläche um size // 2 Pixel wachsen oder schrumpfen."""
    return np.asarray(picture(mask).filter((ImageFilter.MaxFilter if grow else ImageFilter.MinFilter)(size))) > 127


def coarse(mask, step):
    """Verkleinert um den Faktor step. Ein Feld zählt, sobald ein Pixel darin gesetzt ist."""
    size = (max(1, mask.shape[1] // step), max(1, mask.shape[0] // step))
    return np.asarray(picture(mask).resize(size, Image.BOX)) > 0


def fine(mask, shape):
    return np.asarray(picture(mask).resize((shape[1], shape[0]), Image.NEAREST)) > 127


def flood(seed, allowed):
    """Breitet seed innerhalb von allowed aus, bis sich nichts mehr ändert."""
    seed = seed & allowed
    count = -1
    while count != (count := int(seed.sum())):
        for _ in range(8):
            grown = seed.copy()
            grown[1:] |= seed[:-1]
            grown[:-1] |= seed[1:]
            grown[:, 1:] |= seed[:, :-1]
            grown[:, :-1] |= seed[:, 1:]
            seed = grown & allowed
    return seed


def largest(mask, step):
    """Behält die Fläche, die am dichtesten Fleck der Maske hängt, und verwirft verstreute Reste."""
    small = coarse(mask, step)
    if not small.any():
        return mask
    density = np.asarray(picture(small).filter(ImageFilter.BoxBlur(6)), dtype=np.float32)
    y, x = np.unravel_index(int(density.argmax()), density.shape)
    seed = np.zeros_like(small)
    seed[max(y - 6, 0):y + 7, max(x - 6, 0):x + 7] = True
    return mask & fine(flood(seed, small), mask.shape)


def fill_holes(mask, step):
    """Füllt Löcher, die vom Rand des Bildes aus nicht erreichbar sind."""
    free = np.pad(~coarse(mask, step), 1, constant_values=True)
    seed = np.zeros_like(free)
    seed[0], seed[-1], seed[:, 0], seed[:, -1] = True, True, True, True
    holes = (free & ~flood(seed, free))[1:-1, 1:-1]
    if not holes.any():
        return mask
    size = 2 * step + 1  # Schließt den schmalen Ring, den das grobe Raster am Lochrand übrig lässt.
    return morph(morph(mask | fine(holes, mask.shape), size, True), size, False)


def empty_table(files, size):
    """Bild des leeren Tellers und die Zone, in der das Objekt liegen kann, aus der Serie geschätzt."""
    chosen = files[::max(1, -(-len(files) // SAMPLES))]
    if len(chosen) < 4:
        raise MaskError(tr("Für Masken sind mindestens 4 Fotos nötig oder ein Foto des leeren Tellers "
                           "mit dem Namen leerbild.jpg."))
    frames = np.stack([load(file, size).astype(np.uint8) for file in chosen])
    median = np.median(frames, axis=0).astype(np.float32)
    activity = np.zeros(median.shape[:2], dtype=np.float32)
    for frame in frames:
        np.maximum(activity, np.abs(frame - median).max(axis=2), out=activity)
    moving = largest(morph(morph(activity > MOVING, 5, False), 5, True), 4)
    if moving.sum() < moving.size / 2000:
        raise MaskError(tr("Die Fotos unterscheiden sich kaum. Für ein Objekt, das aus jeder Richtung gleich "
                           "aussieht, ein Foto des leeren Tellers als leerbild.jpg in den Ordner legen."))
    zone = np.zeros_like(moving)
    for y in np.nonzero(moving.any(axis=1))[0]:
        columns = np.nonzero(moving[y])[0]
        zone[y, columns[0]:columns[-1] + 1] = True
    zone = morph(zone, 31, True)
    background = median.copy()
    width = zone.shape[1]
    for y in np.nonzero(zone.any(axis=1))[0]:
        columns = np.nonzero(zone[y])[0]
        first, last = columns[0], columns[-1]
        left = median[y, max(first - 8, 0):first].mean(axis=0) if first else None
        right = median[y, last + 1:last + 9].mean(axis=0) if last + 1 < width else None
        left, right = (right if left is None else left), (left if right is None else right)
        if left is None:
            continue
        blend = np.linspace(0, 1, last - first + 1, dtype=np.float32)[:, None]
        background[y, first:last + 1] = left * (1 - blend) + right * blend
    return background, zone


def object_mask(frame, background, zone, scale):
    """Maske eines Bildes. scale ist die Bildbreite im Verhältnis zur Rechengröße des Hintergrunds."""
    light, light_back = frame.mean(axis=2), background.mean(axis=2)
    color = np.abs((frame - light[..., None]) - (background - light_back[..., None])).max(axis=2)
    ratio = light / np.maximum(light_back, 1)
    shadow = (color < 12) & (ratio > 0.55) & (ratio < 1.08)
    mask = (np.abs(frame - background).max(axis=2) > DIFFERENT) & ~shadow & zone
    speck, gap = 2 * scale + 1, 8 * scale + 1
    mask = morph(morph(mask, speck, False), speck, True)   # Einzelne Pixel und dünne Linien entfernen
    mask = largest(mask, 4 * scale)
    mask = morph(morph(mask, gap, True), gap, False)       # Schmale Spalten schließen
    return morph(fill_holes(mask, 2 * scale), 3, True)     # Ein Pixel Sicherheitsrand


def create_masks(folder, progress=None, target=None):
    """Schreibt zu jedem JPG im Ordner eine Maske und liefert deren Pfade. Vorhandene Masken werden ersetzt."""
    folder = Path(folder)
    target = Path(target or folder)
    try:
        files = photos(folder)
        if not files:
            raise MaskError(tr("Im Ordner liegen keine JPG-Fotos. Masken entstehen nur aus JPG."))
        with Image.open(files[0]) as first:
            full = first.size
        factor = max(1, round(full[0] / 1400))
        small = (full[0] // factor, full[1] // factor)
        scale = 2 if factor >= 2 else 1
        middle = (small[0] * scale, small[1] * scale)
        empty = next((file for file in folder.iterdir() if file.name.lower() == EMPTY), None)
        if empty is not None:
            background, zone = load(empty, small), np.ones(small[::-1], dtype=bool)
        else:
            background, zone = empty_table(files, small)
        background = np.asarray(Image.fromarray(background.astype(np.uint8)).resize(middle, Image.BILINEAR),
                                dtype=np.float32)
        zone = fine(zone, middle[::-1])
        # Gerechnet wird nur im Ausschnitt um die Zone, das spart den größten Teil der Zeit.
        rows, columns = np.nonzero(zone.any(axis=1))[0], np.nonzero(zone.any(axis=0))[0]
        cut = (slice(max(rows[0] - 40, 0), rows[-1] + 41), slice(max(columns[0] - 40, 0), columns[-1] + 41))
        background, zone = background[cut], zone[cut]
        target.mkdir(parents=True, exist_ok=True)
        written = []
        for number, file in enumerate(files, 1):
            with Image.open(file) as image:
                if image.size != full:
                    raise MaskError(tr("Die Fotos im Ordner sind unterschiedlich groß: {name}").format(name=file.name))
            mask = np.zeros(middle[::-1], dtype=bool)
            mask[cut] = object_mask(load(file, middle)[cut], background, zone, scale)
            result = picture(mask).resize(full, Image.BICUBIC).point(lambda value: 255 if value > 127 else 0)
            path = target / (file.name + SUFFIX)
            result.save(path)
            written.append(path)
            if progress:
                progress(number, len(files))
        return written
    except (OSError, ValueError, MemoryError) as error:
        raise MaskError(tr("Masken konnten nicht erstellt werden: {error}").format(error=error)) from error
