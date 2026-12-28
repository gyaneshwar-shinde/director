"""Capability matrix and setup. Every capability lists its providers in preference order; DIRECTOR uses the
first one available, so no single tool, model or service is a hard dependency."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .common import CACHE, ENGINE, HOME, _find_bin, info, run


def _has_mod(m: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(m) is not None


def capabilities() -> list[tuple[str, list[tuple[str, bool, str]]]]:
    ffm = _find_bin("ffmpeg")
    filters = run([ffm, "-hide_banner", "-filters"], check=False).stdout if ffm else ""
    hasf = lambda f: f" {f} " in filters
    hf = CACHE / "models" / "hf" / "hub"
    ggml = list((CACHE / "models" / "ggml").glob("*.bin")) if (CACHE / "models" / "ggml").exists() else []
    env = lambda k: bool(os.environ.get(k))
    hig = shutil.which("higgsfield")
    return [
        ("media core", [("ffmpeg-full", bool(ffm) and hasf("ass"), "cut, grade, audio, encode"), ("ffmpeg (basic)", bool(ffm), "no libass/vidstab")]),
        ("transcription", [("mlx-whisper large-v3-turbo", _has_mod("mlx_whisper") and (hf / "models--mlx-community--whisper-large-v3-turbo").exists(), "en/hi + 97 languages, word timestamps"),
                           ("whisper.cpp + GGML model", bool(shutil.which("whisper-cli")) and bool(ggml), f"models: {[g.name for g in ggml] or 'none in cache/models/ggml (e.g. Hinglish fine-tune)'}"),
                           ("ffmpeg whisper filter", hasf("whisper"), "last resort")]),
        ("face tracking / reframe", [("OpenCV YuNet", _has_mod("cv2") and bool(list((CACHE / "models").rglob("face_detection_yunet*.onnx"))), "")]),
        ("person matte / background removal", [("Apple Vision (swift)", bool(shutil.which("swiftc")), "compiled on first use")]),
        ("compositing / motion graphics", [("Remotion engine", (ENGINE / "node_modules" / "remotion").exists(), "primary renderer"),
                                           ("ffmpeg lite renderer", bool(ffm) and hasf("ass"), "fallback: cuts + captions + audio")]),
        ("icons / vector animation", [("Lucide icons", (ENGINE / "node_modules" / "lucide-static").exists(), "ISC licence, built in"), ("Lottie player", (ENGINE / "node_modules" / "lottie-web").exists(), "plays .json / .lottie files"),
                                      ("Google animated emoji", True, "CC BY 4.0, credit required"), ("LottieFiles", True, "you download, `assets add` files it")]),
        ("stabilisation", [("vid.stab", hasf("vidstabdetect"), ""), ("deshake", hasf("deshake"), "fallback")]),
        ("denoise", [("afftdn", hasf("afftdn"), "default"), ("arnndn", hasf("arnndn"), "needs an .rnnn model file")]),
        ("loudness / mastering", [("loudnorm + ebur128", hasf("loudnorm") and hasf("ebur128"), "")]),
        ("news research", [("Google News, GDELT, publisher feeds, PIB", True, "no key needed"), ("Guardian", env("GUARDIAN_API_KEY"), "set GUARDIAN_API_KEY (free)"), ("NewsAPI", env("NEWSAPI_KEY"), "set NEWSAPI_KEY (free)"), ("Trove", env("TROVE_API_KEY"), "set TROVE_API_KEY (free)")]),
        ("sound effects", [("procedural synth", _has_mod("scipy"), "original, licence-free"), ("Freesound", env("FREESOUND_API_KEY"), "set FREESOUND_API_KEY")]),
        ("music", [("generative bed", _has_mod("scipy"), "original, licence-free; functional rather than memorable"), ("ccMixter (CC BY)", True, "keyless API"),
                   ("Higgsfield audio", bool(hig), "AI generation, uses account credits: ask before spending")]),
        ("stock video", [("Pexels", env("PEXELS_API_KEY"), "set PEXELS_API_KEY (free)"), ("Pixabay", env("PIXABAY_API_KEY"), "set PIXABAY_API_KEY (free)"),
                         ("NASA", True, "public domain"), ("Wikimedia Commons", True, "per-file licences"), ("Internet Archive", True, "PD / CC items")]),
        ("stock images", [("Pexels", env("PEXELS_API_KEY"), ""), ("Pixabay", env("PIXABAY_API_KEY"), ""), ("Unsplash", env("UNSPLASH_ACCESS_KEY"), "set UNSPLASH_ACCESS_KEY (free)"),
                          ("Wikimedia Commons", True, ""), ("NASA", True, ""), ("Openverse (also Smithsonian, NYPL, Rawpixel, StockSnap, BHL)", True, "anonymous quota is small"),
                          ("The Met, Cleveland Museum, Wellcome Collection", True, "keyless, public domain / CC0"), ("Europeana", env("EUROPEANA_API_KEY"), "set EUROPEANA_API_KEY (free)"),
                          ("Flickr Commons", env("FLICKR_API_KEY"), "set FLICKR_API_KEY (free)")]),
        ("AI image / video generation", [("Higgsfield CLI", bool(hig), "uses account credits: ask before spending")]),
        ("reference download", [("yt-dlp", bool(shutil.which("yt-dlp")), "YouTube / Instagram / TikTok links")]),
        ("research", [("agent web search", True, "primary"), ("OpenAlex / Crossref", True, "papers, DOI check"), ("World Bank data", True, "indicators"), ("Wikipedia", True, "leads only")]),
        ("timeline export", [("OpenTimelineIO", _has_mod("opentimelineio"), ".otio + EDL + FCPXML + FCP7 XML")]),
    ]


def doctor():
    print(f"DIRECTOR home: {HOME}")
    free = shutil.disk_usage(str(HOME)).free / 1e9
    print(f"Free disk: {free:.1f} GB" + ("  (LOW: long or 4K projects need more)" if free < 10 else ""))
    for cap, provs in capabilities():
        active = next((n for n, ok, _ in provs if ok), None)
        print(f"\n{cap}: {'-> ' + active if active else 'UNAVAILABLE'}")
        for n, ok, note in provs:
            print(f"   [{'x' if ok else ' '}] {n}" + (f"  ({note})" if note else ""))


def setup():
    """Idempotent install of everything not already present."""
    if not _find_bin("ffmpeg") or not Path("/opt/homebrew/opt/ffmpeg-full").exists():
        info("[setup] brew install ffmpeg-full")
        subprocess.run(["brew", "install", "ffmpeg-full"], check=False)
    if not all((ENGINE / "node_modules" / p).exists() for p in ("remotion", "lottie-web", "lucide-static")):
        info("[setup] npm install (render engine)")
        subprocess.run(["npm", "install", "--no-audit", "--no-fund"], cwd=str(ENGINE), check=False)
    from huggingface_hub import snapshot_download
    for repo in ("mlx-community/whisper-large-v3-turbo", "opencv/face_detection_yunet"):
        info(f"[setup] model {repo}")
        snapshot_download(repo)
    doctor()
