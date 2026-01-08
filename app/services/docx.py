from __future__ import annotations

import os
import re
import shutil
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Callable, Dict, Literal

from PIL import Image, ImageOps


Level = Literal["extreme", "balanced", "basic"]


def compress_docx_to_levels(
    *,
    in_path: Path,
    out_dir: Path,
    original_filename: str,
    set_progress: Callable[[int], None],
) -> Dict[Level, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = _safe_stem(original_filename) or "document"

    cfg: Dict[Level, tuple[int, int]] = {
        "extreme": (1280, 45),
        "balanced": (1920, 65),
        "basic": (2560, 80),
    }

    outputs: Dict[Level, Path] = {}
    steps = [("extreme", 20), ("balanced", 55), ("basic", 85)]
    for level, progress in steps:
        max_dim, jpeg_q = cfg[level]
        set_progress(progress)
        out_path = (out_dir / f"{stem}_{level}.docx").resolve()
        _compress_docx(in_path=in_path, out_path=out_path, max_dim=max_dim, jpeg_quality=jpeg_q, set_progress=set_progress)
        _validate_docx(out_path)
        outputs[level] = out_path

    set_progress(95)
    return outputs


def _safe_stem(filename: str) -> str:
    base = Path(filename or "").name
    stem = Path(base).stem
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("_")
    return stem[:80]


def _compress_docx(*, in_path: Path, out_path: Path, max_dim: int, jpeg_quality: int, set_progress: Callable[[int], None]) -> None:
    # Work on a temp dir, then re-zip.
    with tempfile.TemporaryDirectory(prefix="docx_", dir=str(out_path.parent)) as tmp:
        work = Path(tmp)
        with zipfile.ZipFile(in_path, "r") as zf:
            zf.extractall(work)

        media_dir = work / "word" / "media"
        if media_dir.exists():
            media_files = [p for p in media_dir.iterdir() if p.is_file()]
        else:
            media_files = []

        total = max(1, len(media_files))
        for idx, p in enumerate(media_files):
            # progress: keep in a narrow band during image processing
            set_progress(10 + int(70 * (idx / total)))
            _maybe_reencode_image(p, max_dim=max_dim, jpeg_quality=jpeg_quality)

        # Zip back (DOCX is a zip).
        _zip_dir(work, out_path)


def _maybe_reencode_image(path: Path, *, max_dim: int, jpeg_quality: int) -> None:
    ext = path.suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png"}:
        return

    raw = path.read_bytes()
    try:
        im = Image.open(BytesIO(raw))
        im = ImageOps.exif_transpose(im)
    except Exception:
        return

    # Resize (keep aspect).
    try:
        im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    except Exception:
        # For older Pillow or edge modes
        im.thumbnail((max_dim, max_dim))

    try:
        if ext in {".jpg", ".jpeg"}:
            if im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            buf = BytesIO()
            im.save(buf, format="JPEG", quality=jpeg_quality, optimize=True, progressive=True)
            path.write_bytes(buf.getvalue())
            return

        # PNG: keep extension to avoid docx content-type mismatches.
        has_alpha = "A" in im.getbands()
        buf = BytesIO()
        save_kwargs = {"format": "PNG", "optimize": True, "compress_level": 9}
        if not has_alpha and im.mode not in ("RGB", "L", "P"):
            im = im.convert("RGB")
        im.save(buf, **save_kwargs)
        path.write_bytes(buf.getvalue())
    except Exception:
        return


def _zip_dir(src_dir: Path, out_path: Path) -> None:
    if out_path.exists():
        out_path.unlink()
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(src_dir):
            rootp = Path(root)
            for name in files:
                fp = rootp / name
                arc = fp.relative_to(src_dir).as_posix()
                zf.write(fp, arcname=arc)


def _validate_docx(path: Path) -> None:
    if not path.exists() or path.stat().st_size <= 0:
        raise RuntimeError("DOCX compression produced no output")
    try:
        with zipfile.ZipFile(path, "r") as zf:
            zf.getinfo("word/document.xml")
    except Exception as e:
        raise RuntimeError("Output is not a valid DOCX") from e


