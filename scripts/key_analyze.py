#!/usr/bin/env python3
"""
key_analyze.py — estimate pin-tumbler key bitting from a photo.

Uses only Pillow + numpy (no OpenCV). Good enough as a first-pass that a
vision-capable AI can verify against the raw photo.

Pipeline:
  1. Load, grayscale, downscale if huge
  2. Otsu threshold to mask key silhouette (assumes dark key / light background
     OR vice versa — picks whichever has larger "ink" area)
  3. Rotate so the longest axis is horizontal (via image moments)
  4. Crop to bounding box
  5. Scan each column of the upper half: depth = y of first key pixel from top
  6. Split the blade into N pin segments (default 6), take max depth per segment
  7. Normalize to 0..9 bitting code

Prints JSON with raw depths, normalized bitting, and saves annotated image.
"""
import sys, os, json, math
from PIL import Image, ImageDraw, ImageOps
import numpy as np


def load_gray(path, max_dim=1600):
    im = Image.open(path).convert("L")
    w, h = im.size
    if max(w, h) > max_dim:
        s = max_dim / max(w, h)
        im = im.resize((int(w * s), int(h * s)), Image.LANCZOS)
    return im


def otsu(arr):
    hist, _ = np.histogram(arr, bins=256, range=(0, 255))
    total = arr.size
    sum_total = np.dot(np.arange(256), hist)
    sum_b, w_b, var_max, thresh = 0.0, 0, 0.0, 127
    for t in range(256):
        w_b += hist[t]
        if w_b == 0: continue
        w_f = total - w_b
        if w_f == 0: break
        sum_b += t * hist[t]
        m_b = sum_b / w_b
        m_f = (sum_total - sum_b) / w_f
        v = w_b * w_f * (m_b - m_f) ** 2
        if v > var_max:
            var_max, thresh = v, t
    return thresh


def mask(im):
    arr = np.asarray(im, dtype=np.uint8)
    t = otsu(arr)
    m1 = arr < t
    m2 = arr >= t
    # pick whichever has smaller area (the key is the "foreground", smaller)
    return m1 if m1.sum() < m2.sum() else m2


def orient(m):
    ys, xs = np.where(m)
    if len(xs) < 50:
        raise SystemExit("silhouette too small; check photo contrast")
    x, y = xs.mean(), ys.mean()
    cxx = ((xs - x) ** 2).mean()
    cyy = ((ys - y) ** 2).mean()
    cxy = ((xs - x) * (ys - y)).mean()
    angle = 0.5 * math.degrees(math.atan2(2 * cxy, cxx - cyy))
    return angle


def rotate(im, angle):
    return im.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=255)


def bbox_of(m):
    ys, xs = np.where(m)
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def bitting(mask_arr, bbox, pins=6, bow_frac=0.28, tip_pad=4):
    x0, y0, x1, y1 = bbox
    sub = mask_arr[y0:y1 + 1, x0:x1 + 1]
    h, w = sub.shape
    # for each column, measure y of first True (key pixel) from top
    top_profile = np.full(w, h, dtype=np.int32)
    for c in range(w):
        col = np.where(sub[:, c])[0]
        if len(col):
            top_profile[c] = col[0]
    # ignore bow (handle) region and extreme tip
    s = int(w * bow_frac)
    e = max(s + pins * 3, w - tip_pad)
    blade = top_profile[s:e]
    if len(blade) < pins * 3:
        return {"error": "not enough blade pixels"}
    pin_w = len(blade) // pins
    depths = [int(blade[i * pin_w:(i + 1) * pin_w].max()) for i in range(pins)]
    d_min, d_max = min(depths), max(depths)
    span = max(1, d_max - d_min)
    code = [round((d - d_min) / span * 9) for d in depths]
    return {
        "pins": pins,
        "raw_depth_px": depths,
        "normalized_0_9": code,
        "blade_start_px": s + x0,
        "blade_end_px": e + x0,
        "note": "0=shallowest, 9=deepest. Verify against bitting chart for keyway (SC1=Schlage, KW1=Kwikset, ...)",
    }


def annotate(im, bbox, result, out_path):
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = bbox
    d.rectangle([x0, y0, x1, y1], outline=(0, 255, 0), width=3)
    if "pins" in result:
        w = x1 - x0
        s = result["blade_start_px"]
        e = result["blade_end_px"]
        pin_w = (e - s) // result["pins"]
        for i, code in enumerate(result["normalized_0_9"]):
            cx = s + i * pin_w + pin_w // 2
            d.line([cx, y0, cx, y1], fill=(255, 255, 0), width=1)
            d.text((cx - 4, y0 - 14), str(code), fill=(255, 0, 0))
    im.save(out_path, quality=90)


def main():
    if len(sys.argv) < 2:
        print("usage: key_analyze.py <image>")
        return 2
    path = sys.argv[1]
    im = load_gray(path)
    m = mask(im)
    angle = orient(m)
    im_r = rotate(im, -angle)
    m_r = mask(im_r)
    bb = bbox_of(m_r)
    result = bitting(m_r, bb)
    out_annot = os.path.join(os.path.dirname(os.path.abspath(path)), "key-analyzed.jpg")
    annotate(im_r, bb, result, out_annot)
    print(json.dumps({
        "input": path,
        "annotated": out_annot,
        "rotation_deg_applied": round(-angle, 2),
        "result": result,
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
