"""Portrait segmentation and hex-grid dot-matrix renderer."""

from __future__ import annotations

import base64
import io
import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageFilter


def find_photo(root: Path) -> Path:
    """Locate the user's portrait photo in the workspace."""
    for name in ("me.jpg", "me.jpg.jpeg", "me.jpeg", "me.png"):
        candidate = root / name
        if candidate.exists():
            return candidate
    raise FileNotFoundError("Could not find me.jpg (or me.jpg.jpeg / me.jpeg / me.png)")


def segment_foreground(img_rgb: np.ndarray) -> np.ndarray:
    """Segment the person from the background using GrabCut + morphological cleanup.

    Returns a float32 alpha mask in [0.0, 1.0] with smooth edges.
    """
    h, w = img_rgb.shape[:2]
    # Work at a manageable resolution for fast, clean GrabCut
    scale = min(1.0, 720.0 / max(h, w))
    sw, sh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    small_bgr = cv2.cvtColor(
        cv2.resize(img_rgb, (sw, sh), interpolation=cv2.INTER_AREA),
        cv2.COLOR_RGB2BGR,
    )

    # Initialize GrabCut mask: probable background everywhere by default
    mask = np.full((sh, sw), cv2.GC_PR_BGD, dtype=np.uint8)

    # Definite background: very top strip and upper-left / upper-right outer edges
    mask[: int(sh * 0.04), :] = cv2.GC_BGD
    mask[: int(sh * 0.55), : int(sw * 0.12)] = cv2.GC_BGD
    mask[: int(sh * 0.55), int(sw * 0.90) :] = cv2.GC_BGD

    # If the top corners are a uniform/plain studio background, use clean colour-distance seeding
    border_samples = np.vstack(
        [
            small_bgr[: int(sh * 0.06), : int(sw * 0.15)].reshape(-1, 3),
            small_bgr[: int(sh * 0.06), int(sw * 0.85) :].reshape(-1, 3),
        ]
    ).astype(np.float32)
    is_plain_bg = float(np.mean(np.std(border_samples, axis=0))) < 18.0
    if is_plain_bg:
        bg_med = np.median(border_samples, axis=0)
        dist = np.linalg.norm(small_bgr.astype(np.float32) - bg_med[None, None, :], axis=2)
        mask[dist < 18.0] = cv2.GC_BGD
        mask[dist >= 26.0] = cv2.GC_PR_FGD
        mask[dist >= 48.0] = cv2.GC_FGD
        # Re-apply definite background on top/side outer margins
        mask[: int(sh * 0.03), :] = cv2.GC_BGD
    else:
        # Locate face/skin region via YCrCb skin-tone prior for busy backgrounds
        ycrcb = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2YCrCb)
        skin = (
            (ycrcb[:, :, 1] >= 133)
            & (ycrcb[:, :, 1] <= 173)
            & (ycrcb[:, :, 2] >= 77)
            & (ycrcb[:, :, 2] <= 127)
        )
        head_roi = np.zeros_like(skin, dtype=bool)
        head_roi[int(sh * 0.14) : int(sh * 0.56), int(sw * 0.25) : int(sw * 0.82)] = True
        head_skin = skin & head_roi
        ys_s, xs_s = np.where(head_skin)

        if len(xs_s) > 80:
            cx = int(np.median(xs_s))
            cy = int(np.median(ys_s))
            fw = max(int(sw * 0.16), int(np.percentile(xs_s, 90) - np.percentile(xs_s, 10)))
            fh = max(int(sh * 0.14), int(np.percentile(ys_s, 90) - np.percentile(ys_s, 10)))

            mask[: cy + int(fh * 0.45), : max(0, cx - int(fw * 0.82))] = cv2.GC_BGD
            mask[: cy + int(fh * 0.45), min(sw, cx + int(fw * 0.90)) :] = cv2.GC_BGD

            cv2.ellipse(
                mask,
                (cx - int(fw * 0.06), cy - int(fh * 0.10)),
                (int(fw * 0.68), int(fh * 0.86)),
                0,
                0,
                360,
                cv2.GC_PR_FGD,
                -1,
            )
            cv2.ellipse(
                mask,
                (cx - int(fw * 0.18), min(sh - 1, cy + int(fh * 1.75))),
                (int(fw * 1.55), int(fh * 1.30)),
                0,
                0,
                360,
                cv2.GC_PR_FGD,
                -1,
            )

            cv2.ellipse(mask, (cx, cy), (int(fw * 0.35), int(fh * 0.45)), 0, 0, 360, cv2.GC_FGD, -1)
            cv2.ellipse(
                mask,
                (cx - int(fw * 0.12), max(0, cy - int(fh * 0.62))),
                (int(fw * 0.42), int(fh * 0.24)),
                0,
                0,
                360,
                cv2.GC_FGD,
                -1,
            )
            torso_y = min(sh - 1, cy + int(fh * 1.45))
            cv2.ellipse(
                mask,
                (cx - int(fw * 0.18), torso_y),
                (int(fw * 0.85), int(fh * 0.75)),
                0,
                0,
                360,
                cv2.GC_FGD,
                -1,
            )
        else:
            mask[int(sh * 0.10) : sh, int(sw * 0.15) : int(sw * 0.88)] = cv2.GC_PR_FGD
            mask[int(sh * 0.25) : int(sh * 0.88), int(sw * 0.35) : int(sw * 0.70)] = cv2.GC_FGD

    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    cv2.grabCut(small_bgr, mask, None, bgd_model, fgd_model, 6, cv2.GC_INIT_WITH_MASK)

    fg_bin = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)

    # Remove specks: keep only the largest connected component
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(fg_bin, connectivity=8)
    if num_labels > 1:
        areas = stats[1:, cv2.CC_STAT_AREA]
        largest_label = 1 + int(np.argmax(areas))
        fg_bin = np.where(labels == largest_label, 255, 0).astype(np.uint8)

    # Fill holes inside the foreground silhouette
    inv = cv2.bitwise_not(fg_bin)
    h_inv, w_inv = inv.shape
    flood = inv.copy()
    flood_mask = np.zeros((h_inv + 2, w_inv + 2), np.uint8)
    cv2.floodFill(flood, flood_mask, (0, 0), 0)
    holes = flood
    fg_bin = cv2.bitwise_or(fg_bin, holes)

    # Smooth edges: morphological close + open + Gaussian feathering
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    fg_bin = cv2.morphologyEx(fg_bin, cv2.MORPH_CLOSE, kernel, iterations=2)
    fg_bin = cv2.morphologyEx(fg_bin, cv2.MORPH_OPEN, kernel, iterations=1)

    alpha_small = cv2.GaussianBlur(fg_bin.astype(np.float32) / 255.0, (7, 7), 1.8)
    alpha_small = np.clip((alpha_small - 0.15) / 0.70, 0.0, 1.0)

    alpha_full = cv2.resize(alpha_small, (w, h), interpolation=cv2.INTER_LINEAR)
    return alpha_full


def crop_to_subject(
    img_rgb: np.ndarray, alpha: np.ndarray, pad_ratio: float = 0.08
) -> tuple[np.ndarray, np.ndarray]:
    """Crop image and alpha tightly around the segmented subject."""
    ys, xs = np.where(alpha > 0.2)
    if len(xs) == 0 or len(ys) == 0:
        return img_rgb, alpha
    h, w = alpha.shape
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    pw = int((x1 - x0) * pad_ratio)
    ph = int((y1 - y0) * pad_ratio)
    x0 = max(0, x0 - pw)
    x1 = min(w, x1 + pw)
    y0 = max(0, y0 - ph)
    y1 = min(h, y1 + ph)
    return img_rgb[y0:y1, x0:x1], alpha[y0:y1, x0:x1]


def extract_face_crop(img_rgb: np.ndarray, alpha: np.ndarray, size: int = 160) -> Image.Image:
    """Create a square RGBA WebP-ready headshot crop for the ID card."""
    h, w = img_rgb.shape[:2]
    ys, xs = np.where(alpha > 0.35)
    if len(xs) > 0 and len(ys) > 0:
        y_top = int(ys.min())
        y_bot = int(ys.max())
        subj_h = max(1, y_bot - y_top)
        # Frame head & upper collar cleanly whether close-up or mid-shot
        is_closeup = subj_h > h * 0.82
        band_frac = 0.45 if is_closeup else 0.24
        cy_frac = 0.31 if is_closeup else 0.16
        half_frac = 0.33 if is_closeup else 0.19
        head_band = (ys >= y_top) & (ys <= y_top + int(subj_h * band_frac))
        cx = int(np.mean(xs[head_band])) if np.any(head_band) else int(np.mean(xs))
        cy = y_top + int(subj_h * cy_frac)
        half = min(min(w, h) // 2, max(70, int(subj_h * half_frac)))
    else:
        cx, cy, half = w // 2, h // 3, min(w, h) // 4

    x0 = max(0, cx - half)
    y0 = max(0, cy - half)
    x1 = min(w, x0 + 2 * half)
    y1 = min(h, y0 + 2 * half)
    if x1 - x0 < 2 * half:
        x0 = max(0, x1 - 2 * half)
    if y1 - y0 < 2 * half:
        y0 = max(0, y1 - 2 * half)

    crop_rgb = img_rgb[y0:y1, x0:x1]
    crop_alpha = (alpha[y0:y1, x0:x1] * 255).astype(np.uint8)
    rgba = np.dstack([crop_rgb, crop_alpha])
    pil_crop = Image.fromarray(rgba, mode="RGBA").resize((size, size), Image.Resampling.LANCZOS)

    # Subtle dark lavender backdrop behind transparent cutout for crisp ID card look
    bg = Image.new("RGBA", (size, size), (24, 18, 43, 255))
    bg.alpha_composite(pil_crop)
    return bg


def blend_with_lavender(rgb: np.ndarray, luma: np.ndarray) -> np.ndarray:
    """Tint photo colours gently toward the lavender theme while preserving skin & highlights."""
    lavender_shadow = np.array([138, 114, 232], dtype=np.float32)
    lavender_high = np.array([232, 224, 255], dtype=np.float32)
    theme_tint = lavender_shadow[None, :] * (1.0 - luma[:, None]) + lavender_high[None, :] * luma[:, None]
    blended = rgb.astype(np.float32) * 0.72 + theme_tint * 0.28
    # Boost brightness slightly for glowing dot aesthetic on dark background
    blended = np.clip(blended * 1.12 + 10.0, 0, 255)
    return blended.astype(np.uint8)


def render_dot_portrait(
    img_rgb: np.ndarray,
    alpha: np.ndarray,
    out_w: int = 440,
    out_h: int = 460,
    spacing: float = 5.2,
) -> Image.Image:
    """Redraw the cutout portrait as glowing dots on a hex grid with bloom and rim glow."""
    sh, sw = img_rgb.shape[:2]
    scale = min((out_w - 24) / sw, (out_h - 24) / sh)
    nw, nh = max(1, int(round(sw * scale))), max(1, int(round(sh * scale)))

    resized_rgb = cv2.resize(img_rgb, (nw, nh), interpolation=cv2.INTER_AREA)
    resized_alpha = cv2.resize(alpha, (nw, nh), interpolation=cv2.INTER_LINEAR)

    # Place centered in out_w x out_h canvas
    canvas_rgb = np.zeros((out_h, out_w, 3), dtype=np.uint8)
    canvas_alpha = np.zeros((out_h, out_w), dtype=np.float32)
    ox = (out_w - nw) // 2
    oy = (out_h - nh) // 2
    canvas_rgb[oy : oy + nh, ox : ox + nw] = resized_rgb
    canvas_alpha[oy : oy + nh, ox : ox + nw] = resized_alpha

    # Compute rim glow mask from silhouette edge
    eroded = cv2.erode((canvas_alpha > 0.35).astype(np.uint8), np.ones((7, 7), np.uint8), iterations=1)
    rim = np.clip(canvas_alpha - eroded.astype(np.float32), 0.0, 1.0)
    rim_blur = cv2.GaussianBlur(rim, (21, 21), 6.0)

    # Sample hex grid
    dy = spacing * math.sqrt(3) / 2.0
    dots_layer = np.zeros((out_h, out_w, 4), dtype=np.uint8)

    rows = int(out_h / dy)
    for r_idx in range(rows):
        y = r_idx * dy + spacing * 0.5
        iy = int(round(y))
        if iy < 0 or iy >= out_h:
            continue
        x_offset = (spacing * 0.5) if (r_idx % 2 == 1) else 0.0
        cols = int((out_w - x_offset) / spacing)
        for c_idx in range(cols):
            x = c_idx * spacing + x_offset + spacing * 0.5
            ix = int(round(x))
            if ix < 0 or ix >= out_w:
                continue
            a = float(canvas_alpha[iy, ix])
            if a < 0.15:
                continue
            pix = canvas_rgb[iy, ix].astype(np.float32)
            luma = (0.299 * pix[0] + 0.587 * pix[1] + 0.114 * pix[2]) / 255.0
            col = blend_with_lavender(pix[None, :], np.array([luma], dtype=np.float32))[0]
            radius = max(1, int(round((0.85 + 1.45 * (0.35 + 0.65 * luma)) * (spacing / 5.2))))
            dot_alpha = int(min(255, round(255 * min(1.0, a * 1.15))))
            cv2.circle(
                dots_layer,
                (ix, iy),
                radius,
                (int(col[0]), int(col[1]), int(col[2]), dot_alpha),
                thickness=-1,
                lineType=cv2.LINE_AA,
            )

    pil_dots = Image.fromarray(dots_layer, mode="RGBA")

    # Add soft lavender bloom from the dots
    bloom = pil_dots.filter(ImageFilter.GaussianBlur(radius=6.0))
    bloom_arr = np.array(bloom, dtype=np.float32)
    bloom_arr[:, :, 3] = np.clip(bloom_arr[:, :, 3] * 0.55, 0, 255)
    bloom_img = Image.fromarray(bloom_arr.astype(np.uint8), mode="RGBA")

    # Add rim glow layer in soft lavender (#b8a9f5)
    rim_rgba = np.zeros((out_h, out_w, 4), dtype=np.uint8)
    rim_rgba[:, :, 0] = 192
    rim_rgba[:, :, 1] = 176
    rim_rgba[:, :, 2] = 252
    rim_rgba[:, :, 3] = np.clip(rim_blur * 210.0, 0, 255).astype(np.uint8)
    rim_img = Image.fromarray(rim_rgba, mode="RGBA")

    final_img = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    final_img.alpha_composite(rim_img)
    final_img.alpha_composite(bloom_img)
    final_img.alpha_composite(pil_dots)
    return final_img


def sample_intro_dots(
    img_rgb: np.ndarray,
    alpha: np.ndarray,
    box_x: float,
    box_y: float,
    box_w: float,
    box_h: float,
    target_min: int = 6000,
    target_max: int = 9000,
) -> list[dict[str, Any]]:
    """Sample 6,000-9,000 coarser hex-grid dots (x, y, r, color) for the hero intro."""
    sh, sw = img_rgb.shape[:2]
    scale = min((box_w - 24) / sw, (box_h - 24) / sh)
    nw, nh = sw * scale, sh * scale
    ox = box_x + (box_w - nw) / 2.0
    oy = box_y + (box_h - nh) / 2.0

    # Binary search / tune spacing to land cleanly inside [target_min, target_max]
    spacing = 3.1
    dots: list[dict[str, Any]] = []

    for _ in range(10):
        dots = []
        dy = spacing * math.sqrt(3) / 2.0
        rows = int(nh / dy)
        for r_idx in range(rows):
            ly = r_idx * dy + spacing * 0.5
            iy = min(sh - 1, max(0, int(round(ly / scale))))
            x_offset = (spacing * 0.5) if (r_idx % 2 == 1) else 0.0
            cols = int((nw - x_offset) / spacing)
            for c_idx in range(cols):
                lx = c_idx * spacing + x_offset + spacing * 0.5
                ix = min(sw - 1, max(0, int(round(lx / scale))))
                a = float(alpha[iy, ix])
                if a < 0.22:
                    continue
                pix = img_rgb[iy, ix].astype(np.float32)
                luma = (0.299 * pix[0] + 0.587 * pix[1] + 0.114 * pix[2]) / 255.0
                col = blend_with_lavender(pix[None, :], np.array([luma], dtype=np.float32))[0]
                radius = round(0.95 + 1.15 * (0.3 + 0.7 * luma), 2)
                dots.append(
                    {
                        "x": round(ox + lx, 1),
                        "y": round(oy + ly, 1),
                        "r": radius,
                        "c": f"#{int(col[0]):02x}{int(col[1]):02x}{int(col[2]):02x}",
                    }
                )
        if target_min <= len(dots) <= target_max:
            break
        if len(dots) < target_min:
            spacing *= math.sqrt(len(dots) / ((target_min + target_max) / 2.0))
        else:
            spacing *= math.sqrt(len(dots) / ((target_min + target_max) / 2.0))

    return dots


def pil_to_webp_b64(img: Image.Image, quality: int = 86) -> str:
    """Encode a PIL image as base64 WebP data URI."""
    buf = io.BytesIO()
    img.save(buf, format="WEBP", quality=quality, method=6)
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/webp;base64,{encoded}"


def process_portrait(root: Path, assets_dir: Path) -> dict[str, Any]:
    """Run full portrait pipeline and return assets & intro dots."""
    photo_path = find_photo(root)
    img_bgr = cv2.imread(str(photo_path))
    if img_bgr is None:
        raise RuntimeError(f"Failed to read image: {photo_path}")
    img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)

    alpha = segment_foreground(img_rgb)
    crop_rgb, crop_alpha = crop_to_subject(img_rgb, alpha)

    dot_portrait = render_dot_portrait(crop_rgb, crop_alpha, out_w=420, out_h=450, spacing=5.0)
    face_crop = extract_face_crop(img_rgb, alpha, size=160)

    assets_dir.mkdir(parents=True, exist_ok=True)
    dot_portrait.save(assets_dir / "portrait_dots.webp", format="WEBP", quality=88, method=6)
    face_crop.save(assets_dir / "face_crop.webp", format="WEBP", quality=88, method=6)

    intro_dots = sample_intro_dots(
        crop_rgb,
        crop_alpha,
        box_x=545.0,
        box_y=15.0,
        box_w=420.0,
        box_h=450.0,
        target_min=6200,
        target_max=8400,
    )

    return {
        "portrait_b64": pil_to_webp_b64(dot_portrait, quality=88),
        "face_b64": pil_to_webp_b64(face_crop, quality=88),
        "intro_dots": intro_dots,
    }


if __name__ == "__main__":
    root_dir = Path(__file__).resolve().parent
    res = process_portrait(root_dir, root_dir / "assets")
    print(f"Generated portrait assets. Intro dots count: {len(res['intro_dots'])}")
