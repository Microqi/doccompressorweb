from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Dict, Literal


Level = Literal["extreme", "balanced", "basic"]


def compress_pdf_to_levels(
    *,
    in_path: Path,
    out_dir: Path,
    original_filename: str,
    set_progress: Callable[[int], None],
) -> Dict[Level, Path]:
    gs = shutil.which("gs")
    if not gs:
        raise RuntimeError("Ghostscript not found: please install `ghostscript` so `gs` is available")

    out_dir.mkdir(parents=True, exist_ok=True)
    stem = _safe_stem(original_filename) or "document"

    mapping: Dict[Level, tuple[str, int]] = {
        "extreme": ("screen", 96),
        "balanced": ("ebook", 150),
        "basic": ("printer", 300),
    }

    outputs: Dict[Level, Path] = {}
    steps = [("extreme", 20), ("balanced", 55), ("basic", 85)]
    for level, progress in steps:
        set_progress(progress)
        setting, dpi = mapping[level]
        out_path = (out_dir / f"{stem}_{level}.pdf").resolve()
        _run_ghostscript(gs=gs, in_path=in_path, out_path=out_path, pdfsettings=setting, dpi=dpi)
        _validate_output(out_path)
        outputs[level] = out_path

    set_progress(95)
    return outputs


def _safe_stem(filename: str) -> str:
    base = Path(filename or "").name
    stem = Path(base).stem
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("_")
    return stem[:80]


def _run_ghostscript(*, gs: str, in_path: Path, out_path: Path, pdfsettings: str, dpi: int) -> None:
    # Ghostscript options are sensitive to ordering.
    cmd = [
        gs,
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.4",
        "-dNOPAUSE",
        "-dBATCH",
        "-dSAFER",
        f"-dPDFSETTINGS=/{pdfsettings}",
        "-dDetectDuplicateImages=true",
        "-dCompressFonts=true",
        "-dSubsetFonts=true",
        "-dDownsampleColorImages=true",
        "-dColorImageDownsampleType=/Bicubic",
        f"-dColorImageResolution={dpi}",
        "-dDownsampleGrayImages=true",
        "-dGrayImageDownsampleType=/Bicubic",
        f"-dGrayImageResolution={dpi}",
        "-dDownsampleMonoImages=true",
        "-dMonoImageDownsampleType=/Subsample",
        f"-dMonoImageResolution={min(600, dpi * 2)}",
        f"-sOutputFile={str(out_path)}",
        str(in_path),
    ]

    try:
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except subprocess.CalledProcessError as e:
        err = (e.stderr or "").strip()
        raise RuntimeError(f"Ghostscript failed ({pdfsettings}/{dpi}dpi): {err or 'unknown error'}") from e


def _validate_output(path: Path) -> None:
    if not path.exists():
        raise RuntimeError("Compression produced no output file")
    if path.stat().st_size <= 0:
        raise RuntimeError("Compression output file is empty")


