"""
Image preflight: blur, brightness, resolution, EXIF, ELA, perceptual hash,
and the screen-recapture detector.

Screen-recapture signals combined:
  1. Moire pattern in FFT (peripheral-frequency energy ratio).
  2. Saturation distribution compressed (re-photographed screens lose dynamic range).
  3. Aspect ratio matches common screens when no EXIF present.
  4. Low contrast in shadows (screen black-level is grey).
  5. EXIF coherence: camera EXIF present but image still looks like a screen photo.
"""
from __future__ import annotations

import io
import hashlib
from pathlib import Path
from typing import Tuple

import numpy as np
import cv2
from PIL import Image, ImageChops
from PIL.ExifTags import TAGS
import imagehash

from infra.config import CFG
from infra.cache import CACHE, sha256_bytes
from models.schemas import PerImagePreflight


def load_pil(path: Path) -> Image.Image:
    img = Image.open(path)
    img.load()
    return img


def pil_to_cv(img: Image.Image) -> np.ndarray:
    arr = np.array(img.convert("RGB"))
    return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)


def laplacian_variance(bgr: np.ndarray) -> float:
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def mean_luminance(bgr: np.ndarray) -> float:
    ycrcb = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
    return float(ycrcb[..., 0].mean())


def get_exif(img: Image.Image) -> dict:
    try:
        raw = img._getexif() or {}
    except Exception:
        raw = {}
    return {TAGS.get(k, k): v for k, v in raw.items()}


def ela_anomaly_score(img: Image.Image) -> float:
    """Resave at JPEG q=90, diff with original. High stdev in flat regions = manipulation."""
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=90)
    buf.seek(0)
    recompressed = Image.open(buf)
    diff = ImageChops.difference(img.convert("RGB"), recompressed.convert("RGB"))
    arr = np.array(diff).astype(np.float32)
    gray = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, 100, 200)
    mask = edges == 0
    if mask.sum() < 100:
        return 0.0
    flat_diff = arr.mean(axis=2)[mask]
    return float(flat_diff.std())


def _moire_score(bgr: np.ndarray) -> float:
    """
    Detect Moire interference from photographing a screen.
    Measures energy ratio in mid-frequency FFT bands where Moire patterns appear.
    """
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    h, w = gray.shape
    s = min(h, w)
    y0, x0 = (h - s) // 2, (w - s) // 2
    crop = gray[y0:y0 + s, x0:x0 + s]
    crop = cv2.resize(crop, (512, 512), interpolation=cv2.INTER_AREA)
    crop -= crop.mean()
    f = np.fft.fftshift(np.fft.fft2(crop))
    mag = np.log1p(np.abs(f))
    cy, cx = 256, 256
    yy, xx = np.indices(mag.shape)
    r = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
    band = (r >= 80) & (r <= 180)
    total = mag[r > 5].sum()
    if total < 1e-6:
        return 0.0
    band_energy = mag[band].sum()
    raw = band_energy / total
    band_vals = mag[band]
    peakiness = float((band_vals > band_vals.mean() + 2.0 * band_vals.std()).mean())
    return float(min(1.0, raw * 4.0 + peakiness * 1.5))


def _saturation_compression(bgr: np.ndarray) -> float:
    """Std of saturation. Lower = compressed gamut = likely screen recapture."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    s = hsv[..., 1].astype(np.float32) / 255.0
    return float(s.std())


def _aspect_matches_screen(w: int, h: int, tolerance: float = 0.02) -> bool:
    if w == 0 or h == 0:
        return False
    a = max(w, h) / min(w, h)
    for x, y in CFG.common_screen_aspects:
        target = max(x, y) / min(x, y)
        if abs(a - target) / target < tolerance:
            return True
    return False


def _has_dark_grey_blacks(bgr: np.ndarray) -> bool:
    """Screens cannot render true black — the darkest 5% is greyish, not <10."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    p5 = float(np.percentile(gray, 5))
    return p5 > 25.0


def detect_screen_recapture(
    bgr: np.ndarray, exif: dict
) -> Tuple[bool, float, list[str]]:
    """Returns (is_recapture, moire_score, reason_list)."""
    reasons = []
    moire = _moire_score(bgr)
    sat_std = _saturation_compression(bgr)
    h, w = bgr.shape[:2]
    aspect_screen = _aspect_matches_screen(w, h)
    grey_blacks = _has_dark_grey_blacks(bgr)
    has_camera_exif = bool(exif.get("Make") or exif.get("Model"))

    score = 0
    if moire > CFG.moire_threshold:
        score += 2
        reasons.append(f"moire={moire:.2f}")
    if sat_std < CFG.saturation_std_threshold:
        score += 1
        reasons.append(f"sat_std={sat_std:.2f}")
    if aspect_screen and not has_camera_exif:
        score += 1
        reasons.append("aspect_screen_no_exif")
    if grey_blacks and sat_std < 0.25:
        score += 1
        reasons.append("grey_blacks")
    if has_camera_exif and moire > 0.30 and grey_blacks:
        score += 2
        reasons.append("camera_of_screen")

    return (score >= 3, moire, reasons)


def detect_screenshot(img: Image.Image, exif: dict) -> bool:
    """Pure screenshot (not a photo of a screen) — no camera EXIF, exact device dims."""
    has_camera_exif = bool(exif.get("Make") or exif.get("Model"))
    if has_camera_exif:
        return False
    sw = exif.get("Software", "")
    if isinstance(sw, str) and any(
        t in sw.lower() for t in ("screenshot", "snipping", "screen recorder")
    ):
        return True
    w, h = img.size
    known = {
        (1170, 2532), (1179, 2556), (1290, 2796), (1284, 2778),
        (1080, 1920), (1080, 2400), (1440, 3120), (1440, 2560),
        (1920, 1080), (2560, 1440), (3840, 2160), (2880, 1800),
        (1366, 768), (1440, 900), (2560, 1600),
    }
    if (w, h) in known or (h, w) in known:
        return True
    return False


def quick_text_overlay_check(img: Image.Image) -> bool:
    """Cheap heuristic: high-contrast horizontal text-like banding in top/bottom strips."""
    arr = np.array(img.convert("L"))
    h, w = arr.shape
    strips = [arr[: int(h * 0.15)], arr[int(h * 0.85):]]
    for s in strips:
        if s.size == 0:
            continue
        edges = cv2.Canny(s, 80, 200)
        density = edges.mean() / 255.0
        if 0.04 < density < 0.25:
            row_var = edges.mean(axis=1).std()
            if row_var > 8:
                return True
    return False


def preflight_image(path: Path) -> PerImagePreflight:
    if not path.exists():
        # Return a stub for missing images
        return PerImagePreflight(
            image_id=path.stem,
            path=str(path),
            sha256="",
            phash="",
            blurry=True,
            low_light=False,
            resolution_ok=False,
            is_screenshot=False,
            is_screen_recapture=False,
            moire_score=0.0,
            ela_anomaly=False,
            text_overlay=False,
            exif_present=False,
            width=0,
            height=0,
            flags=["blurry_image"],
        )

    raw_bytes = path.read_bytes()
    sha = sha256_bytes(raw_bytes)

    cached = CACHE.get_preflight(sha)
    if cached:
        return PerImagePreflight(**cached)

    img = load_pil(path)
    bgr = pil_to_cv(img)
    exif = get_exif(img)
    w, h = img.size

    blur_v = laplacian_variance(bgr)
    lum = mean_luminance(bgr)
    blurry = blur_v < CFG.blur_threshold
    low_light = lum < CFG.low_light_low or lum > CFG.low_light_high
    resolution_ok = min(w, h) >= 256

    phash_val = str(imagehash.phash(img))
    ela = ela_anomaly_score(img)
    ela_flag = ela > CFG.ela_threshold

    is_ss = detect_screenshot(img, exif)
    is_recap, moire, _ = detect_screen_recapture(bgr, exif)
    text_overlay = quick_text_overlay_check(img)
    exif_present = bool(exif.get("DateTimeOriginal") or exif.get("Make"))

    flags = []
    if blurry:
        flags.append("blurry_image")
    if low_light:
        flags.append("low_light_or_glare")
    if not resolution_ok:
        flags.append("blurry_image")
    if is_ss:
        flags.append("non_original_image")
    if is_recap:
        flags.append("non_original_image")
    if ela_flag:
        flags.append("possible_manipulation")
    if text_overlay:
        flags.append("text_instruction_present")

    pre = PerImagePreflight(
        image_id=path.stem,
        path=str(path),
        sha256=sha,
        phash=phash_val,
        blurry=blurry,
        low_light=low_light,
        resolution_ok=resolution_ok,
        is_screenshot=is_ss,
        is_screen_recapture=is_recap,
        moire_score=moire,
        ela_anomaly=ela_flag,
        text_overlay=text_overlay,
        exif_present=exif_present,
        width=w,
        height=h,
        flags=list(set(flags)),
    )

    CACHE.set_preflight(sha, pre.model_dump())
    CACHE.register_phash(phash_val, sha)
    return pre


def encode_for_api(path: Path, max_long_edge: int) -> tuple[str, bytes]:
    """Resize and JPEG-encode for the Anthropic API."""
    img = load_pil(path).convert("RGB")
    w, h = img.size
    if max(w, h) > max_long_edge:
        scale = max_long_edge / max(w, h)
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return "image/jpeg", buf.getvalue()
