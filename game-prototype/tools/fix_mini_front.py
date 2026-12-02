r"""Build art-src/mini_run_front.png (2x2 front run cycle) from the Nano Banana Pro attempt.

    ..\.venv\Scripts\python tools\fix_mini_front.py art-gen\mini_run_front_213957_1.png

The model drew the shoes right (buckle on top, no sole) but put the same foot forward in frames
1 and 3. Frame 1 is rebuilt from frame 3 by mirroring only the legs band around the body axis:
the left foot steps forward while head, shine and arms stay as drawn (light keeps coming from
the top left, and the forward arm becomes the one opposite to the forward foot).
"""
from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cut_frames import white_bg  # noqa: E402


def body_axis(cell: np.ndarray) -> float:
    a = cell[..., 3] > 128
    ys, xs = np.nonzero(a)
    top = ys.min() + (ys.max() - ys.min()) * 0.25      # the cap of the okra: rigid and centered
    sel = ys < top
    return float(xs[sel].mean())


def legs_band(cell: np.ndarray, ax: float) -> tuple[int, int]:
    """(first row, half width) of the legs: below where the body tapers, as wide as the shoes."""
    a = cell[..., 3] > 128
    ys = np.nonzero(a.any(axis=1))[0]
    y0, y1 = int(ys.min()), int(ys.max())
    xi = int(round(ax))

    def axis_run(y):
        row = a[y]
        if not row[xi]:
            return 0
        l = xi
        while l > 0 and row[l - 1]:
            l -= 1
        r = xi
        while r < len(row) - 1 and row[r + 1]:
            r += 1
        return r - l + 1

    widths = [axis_run(y) for y in range(y0, y1 + 1)]
    widest = int(np.argmax(widths))
    start = y1
    for k in range(widest, len(widths)):
        if widths[k] < 0.45 * widths[widest]:
            start = y0 + k
            break
    # shoes: the lowest 22% of the character
    feet = a[int(y1 - (y1 - y0) * 0.22):y1 + 1]
    fx = np.nonzero(feet.any(axis=0))[0]
    half = int(max(abs(fx.min() - ax), abs(fx.max() - ax)) + 12)
    return start - 6, half


def main():
    src = Path(sys.argv[1])
    img = white_bg(cv2.imread(str(src), cv2.IMREAD_UNCHANGED))
    h, w = img.shape[:2]
    ch, cw = h // 2, w // 2
    cells = [img[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw].copy() for r in range(2) for c in range(2)]
    f3 = cells[2]
    ax = body_axis(f3)
    y, half = legs_band(f3, ax)
    flipped = cv2.flip(f3, 1)
    shift = int(round(2 * ax - (cw - 1)))               # mirror around the body axis, not the cell center
    m = np.float32([[1, 0, shift], [0, 1, 0]])
    flipped = cv2.warpAffine(flipped, m, (cw, ch), borderValue=(0, 0, 0, 0))
    # legs = what, inside the band, is connected to the feet (hanging fists are separate blobs)
    def legs_mask(cell):
        band = np.zeros(cell.shape[:2], np.uint8)
        band[y:] = (cell[y:, :, 3] > 40).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(band, 8)
        bottom = max(st[i, cv2.CC_STAT_TOP] + st[i, cv2.CC_STAT_HEIGHT] for i in range(1, n))
        keep = [i for i in range(1, n) if st[i, cv2.CC_STAT_TOP] + st[i, cv2.CC_STAT_HEIGHT] >= bottom - 20]
        return np.isin(lab, keep)

    old_legs = legs_mask(f3)
    new_legs = legs_mask(flipped)
    f1 = f3.copy()
    f1[old_legs & ~new_legs] = 0                                  # erase the original legs
    soft = cv2.GaussianBlur(new_legs.astype(np.float32), (0, 0), 0.8)[..., None]
    f1 = (f1.astype(np.float32) * (1 - soft) + flipped.astype(np.float32) * soft).astype(np.uint8)
    # fade the seam where the mirrored legs meet the body
    for yy in range(y, min(ch, y + 8)):
        t = (yy - y) / 8
        f1[yy] = (f3[yy].astype(np.float32) * (1 - t) + f1[yy].astype(np.float32) * t).astype(np.uint8)
    cells[0] = f1
    out = np.zeros_like(img)
    for i, c in enumerate(cells):
        r, k = divmod(i, 2)
        out[r * ch:(r + 1) * ch, k * cw:(k + 1) * cw] = c
    dst = HERE.parent / "art-src" / "mini_run_front.png"
    cv2.imwrite(str(dst), out)
    print(f"axis x={ax:.0f}, legs from y={y} of {ch}, half width {half} -> {dst}")


if __name__ == "__main__":
    main()
