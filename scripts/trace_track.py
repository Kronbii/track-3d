"""Extract the centerline of a racing track from a PNG and save an ordered
closed-loop of points to JSON.

Input:  /tmp/track_input-1.png   (the PDF-rendered or copied track image)
Output: /tmp/track_centerline.json
        /tmp/track_skeleton.png  (debug overlay: red skeleton on original)

The track is assumed to be a single closed loop, drawn in any shade darker
than the background. Threshold + Zhang-Suen thinning + greedy walk.
"""
import json
import math
from collections import defaultdict

import cv2
import numpy as np

SRC = "/tmp/track_input-1.png"
OUT_JSON = "/tmp/track_centerline.json"
OUT_DEBUG = "/tmp/track_skeleton.png"
RESAMPLE_N = 250            # number of points to write to JSON


def main():
    img = cv2.imread(SRC, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise SystemExit(f"Could not read {SRC}")
    H, W = img.shape
    print(f"Image: {W} x {H}")

    # Threshold: track (any shade darker than ~230) → white in mask
    _, mask = cv2.threshold(img, 230, 255, cv2.THRESH_BINARY_INV)

    # De-noise
    kernel = np.ones((3, 3), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)

    # Keep only the largest connected component
    n_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n_labels > 1:
        biggest = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        mask = np.where(labels == biggest, 255, 0).astype(np.uint8)
    track_pixels = int((mask > 0).sum())
    print(f"Track pixels: {track_pixels}")

    # Thin to a 1-pixel skeleton
    skel = cv2.ximgproc.thinning(mask, thinningType=cv2.ximgproc.THINNING_ZHANGSUEN)
    skel_pixels = int((skel > 0).sum())
    print(f"Skeleton pixels: {skel_pixels}")

    # Debug overlay (red skeleton on original gray)
    debug = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    debug[skel > 0] = (0, 0, 255)
    cv2.imwrite(OUT_DEBUG, debug)
    print(f"Debug overlay -> {OUT_DEBUG}")

    # ---- Walk the skeleton as a closed loop ----
    ys, xs = np.where(skel > 0)
    pixels = set(zip(xs.tolist(), ys.tolist()))

    def neighbors8(p):
        x, y = p
        return [(x + dx, y + dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                if (dx or dy) and (x + dx, y + dy) in pixels]

    n_neighbors = {p: len(neighbors8(p)) for p in pixels}
    n_branch = sum(1 for v in n_neighbors.values() if v > 2)
    n_end = sum(1 for v in n_neighbors.values() if v < 2)
    print(f"Branch points: {n_branch}, Endpoints: {n_end}")

    start = next((p for p, v in n_neighbors.items() if v == 2), next(iter(pixels)))

    def walk(start_pt):
        path = [start_pt]
        visited = {start_pt}
        prev = None
        cur = start_pt
        while True:
            nbrs = [n for n in neighbors8(cur) if n != prev and n not in visited]
            if not nbrs:
                # Try to close back to start
                if start_pt in neighbors8(cur) and len(path) > 10:
                    break
                nbrs = [n for n in neighbors8(cur) if n != prev]
                if not nbrs:
                    break
            if prev is None:
                nxt = nbrs[0]
            else:
                dir_prev = (cur[0] - prev[0], cur[1] - prev[1])

                def score(n):
                    d = (n[0] - cur[0], n[1] - cur[1])
                    return d[0] * dir_prev[0] + d[1] * dir_prev[1]
                nxt = max(nbrs, key=score)
            path.append(nxt)
            visited.add(nxt)
            prev, cur = cur, nxt
            if len(path) > len(pixels) + 10:
                break
        return path

    loop = walk(start)
    coverage = len(loop) / max(1, len(pixels))
    print(f"Walked loop: {len(loop)} pts (coverage {coverage:.1%})")

    # Resample to N evenly spaced points
    arr = np.array(loop, dtype=np.float64)

    def resample(points, n):
        seg = np.linalg.norm(np.diff(points, axis=0), axis=1)
        cum = np.concatenate(([0.0], np.cumsum(seg)))
        total = cum[-1]
        targets = np.linspace(0, total, n, endpoint=False)
        out = []
        j = 0
        for t in targets:
            while j < len(cum) - 1 and cum[j + 1] < t:
                j += 1
            if j >= len(cum) - 1:
                out.append(points[-1])
                continue
            seg_len = cum[j + 1] - cum[j]
            a = 0.0 if seg_len == 0 else (t - cum[j]) / seg_len
            out.append(points[j] * (1 - a) + points[j + 1] * a)
        return np.array(out)

    resampled = resample(arr, RESAMPLE_N)
    print(f"Resampled: {len(resampled)} pts")

    data = {
        "image_size": [W, H],
        "points_px": resampled.tolist(),     # [x, y] in pixels, y points DOWN
        "track_pixels": track_pixels,
        "skel_pixels": skel_pixels,
        "branch_points": n_branch,
        "endpoints": n_end,
        "coverage": coverage,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(data, f)
    print(f"Wrote {OUT_JSON}")


if __name__ == "__main__":
    main()
