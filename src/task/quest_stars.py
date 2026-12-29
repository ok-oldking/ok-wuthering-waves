import cv2
import numpy as np

from ok import Box


def quest_stars(frame):
    """Find a white star inside a continuous pale gold ring, even against a lamp."""
    h, w = frame.shape[:2]
    r = h * .013
    x0, y0 = int(.10 * w), int(.09 * h)
    crop = frame[y0:int(.81 * h), x0:w-x0, :3]
    white = cv2.inRange(crop, (222, 230, 235), (255, 255, 255))
    size = max(1, round(r * .21)) | 1
    cores = cv2.erode(white, np.ones((size, size), np.uint8))
    _, _, stats, centers = cv2.connectedComponentsWithStats(cores)
    angles = np.arange(32) * np.pi / 16
    rays = np.column_stack((np.cos(angles), np.sin(angles)))
    samples = rays[:, None, :] * (r * np.array([.88, 1., 1.12]))[:, None]
    matches = []
    for (_, _, bw, bh, _), center in zip(stats[1:], centers[1:]):
        if max(bw, bh) > r * 2:
            continue
        x, y = center + [x0, y0]
        points = np.rint(samples + [x, y]).astype(int)
        b, g, red = frame[points[..., 1], points[..., 0], :3].astype(int).T
        ring = (red > 207) & (g > 191) & (red - b > 36) & (b > 90)
        inside = np.rint(.62 * r * rays + [x, y]).astype(int)
        dark = frame[inside[:, 1], inside[:, 0], 1] < 205
        if ring.any(axis=0).sum() >= 27 and dark.sum() >= 18:
            matches.append(Box(round(x-r), round(y-r), round(2*r), round(2*r), name='main_quest_world'))
    return matches


def checklist_star(frame):
    """Aim at an actual objective, preferring the one closest to straight ahead."""
    return min(quest_stars(frame), key=lambda box: abs(box.center()[0] - frame.shape[1]/2),
               default=None)
