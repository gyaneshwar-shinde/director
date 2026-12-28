"""Effects registry: what each effect is for, how to call it, what it clashes with (registry/effects.json).
`list`, `show` and `kit` help choose; `check` tests a plan against the restraint rules; `preview` renders every effect so it can be seen working."""
from __future__ import annotations

import json
from pathlib import Path

from .common import CACHE, HOME, REGISTRY, die, fmt_time, info, read_json, write_json

LAYER_FX = {"Parallax": "parallax", "PaperCutout": "paper-cutout", "PaperWipe": "torn-paper", "Newspaper": "newspaper", "ArticleHighlight": "article-highlight",
            "Board": "investigative-board", "Annotate": "hand-drawn-annotation", "FreezeFrame": "freeze-frame", "SplitScreen": "split-screen", "Typewriter": "typewriter",
            "Scramble": "scramble-text", "MaskReveal": "masked-reveal", "Headline": "editorial-headline", "Map": "animated-map", "Timeline": "timeline", "Stat": "animated-counter",
            "BarChart": "animated-chart", "LineChart": "animated-chart", "Comparison": "animated-chart", "LowerThird": "lower-third", "KineticText": "kinetic-type",
            "Title": "kinetic-type", "TrailerCard": "kinetic-type"}
EVENT_FX = {"snapzoom": "snap-zoom", "crashzoom": "crash-zoom", "whip": "whip-pan", "rgbsplit": "rgb-split", "glitch": "glitch", "frameskip": "frame-skip", "shake": "shake"}
MASKS = {"iris", "diagonal", "split", "blinds", "wipe", "wipe-up", "wipe-left", "wipe-down"}
QUIET = {"SourceTag", "ProgressBar", "Letterbox", "Backdrop", "Particles", "LightLeak", "Flash", "PaperWipe"}     # never counted as on-screen clutter
TEXT_SIZE_MIN = 30          # px on a 1080-wide frame; smaller than this is not readable on a phone


def load() -> dict:
    reg = read_json(REGISTRY / "effects.json", default=None)
    if not reg:
        die("registry/effects.json is missing")
    return reg


def by_id(reg: dict) -> dict:
    return {e["id"]: e for e in reg["effects"]}


def show_list(family: str | None = None, status: str | None = None) -> None:
    reg = load()
    for fam in ("documentary", "news", "fast-cut", "filter", "typography", "sound"):
        rows = [e for e in reg["effects"] if e["family"] == fam and (not family or family == fam) and (not status or e["status"] == status)]
        if not rows:
            continue
        print(f"\n{fam.upper()}")
        for e in rows:
            print(f"  {e['id']:<24} {e['status']:<9} {e['use']}")
    if not family or family == "filter":
        print("\nLOOKS (grade.look, or grade.looks for one passage)")
        for k, v in reg["looks"].items():
            print(f"  {k:<24} {v.get('status', 'built'):<9} {v['purpose']}")
    print("\nstatus: " + "; ".join(f"{k} = {v}" for k, v in reg["status_key"].items()))


def show_one(name: str) -> None:
    reg = load()
    e = by_id(reg).get(name) or reg["looks"].get(name)
    if not e:
        die(f"no effect or look called '{name}'. Try `director effects list`")
    print(json.dumps(e, indent=1, ensure_ascii=False))


def kit(profile: str | None) -> None:
    reg = load()
    if not profile or profile not in reg["profiles"]:
        print("Profiles (set meta.profile in the storyboard):")
        for k, v in reg["profiles"].items():
            print(f"  {k:<14} {v['for']}")
        return
    p, ids = reg["profiles"][profile], by_id(reg)
    print(f"{profile}: {p['for']}\n  shot length {p['shot_len'][0]}-{p['shot_len'][1]} s; motion {p['motion']}\n  transitions: {p['transitions']}")
    print(f"  limits: {p['heavy_per_min']} strong effects a minute, {p['transition_kinds']} kinds of transition, {p['sound_moments_per_min']} sound-effect moments a minute, {p['overlays']} things on screen at once")
    print(f"  looks to consider: {', '.join(p['looks'])}\n  reach for:")
    for i in p["reach_for"]:
        e = ids.get(i)
        print(f"    {i:<24} {e['purpose'] if e else '?'}")
    print("  Choose a few of these for a reason; a kit is a shortlist, not a checklist.")


# ---------------------------------------------------------------------------------------------- plan check

def used(r: dict, reg: dict) -> list[dict]:
    """Every effect use in a resolved plan: {id, t (sec), weight, what}."""
    fps, ids, out = r["meta"]["fps"], by_id(reg), []
    def add(i, frame, what):
        out.append({"id": i, "t": frame / fps, "weight": ids.get(i, {}).get("weight", reg["events"].get(i, {}).get("weight", 2)), "what": what})
    for L in r["layers"]:
        i = LAYER_FX.get(L["type"])
        if L["type"] == "Print":
            i = "photocopy" if L["props"].get("mode") == "photocopy" else "halftone"
        if i:
            add(i, L["from"], f"layer {L['id']}")
        for edge in ("enter", "exit"):
            if (L.get(edge) or {}).get("type") in MASKS - {"wipe", "wipe-up"}:
                add("mask-transition", L["from"] if edge == "enter" else L["from"] + L["frames"], f"layer {L['id']} {edge}")
        if L["type"] == "Video" and L["props"].get("ramp"):
            add("speed-ramp", L["from"], f"layer {L['id']}")
    for e in r.get("fx", []):
        add(EVENT_FX.get(e["type"], e["type"]), e["from"], f"fx {e['type']}")
    for s in r["spine"]:
        tr = (s.get("transition") or {}).get("type")
        if tr in ("whip", "whip-up"):
            add("whip-pan", s["from"], f"cut into {s['id']}")
        elif tr == "glitch":
            add("glitch", s["from"], f"cut into {s['id']}")
    g = r.get("grade", {})
    for name, frame in [(g.get("look"), 0)] + [(x["look"], x["from"]) for x in g.get("ranges", [])]:
        if name in ("vintage-archival", "super-8"):
            add("archival-film", frame, f"look {name}")
    if sum(1 for L in r["layers"] if L["type"] == "PaperCutout" and L["props"].get("stopmotion", 8)) >= 3:
        add("stop-motion-collage", 0, "three or more stop-motion cut-outs")
    return out


def flashes(r: dict) -> list[float]:
    fps, out = r["meta"]["fps"], []
    for L in r["layers"]:
        if L["type"] == "Flash" or L["props"].get("flashIn") or (L["type"] == "FreezeFrame" and L["props"].get("flash", 0.7)):
            out.append(L["from"] / fps)
    out += [s["from"] / fps for s in r["spine"] if (s.get("transition") or {}).get("type") == "flash"]
    out += [e["from"] / fps for e in r.get("fx", []) if e["type"] == "glitch"]
    return sorted(out)


def check(project: Path, r: dict | None = None) -> list[tuple[str, str]]:
    """Restraint rules: no strobing, no pile-ups, no clashing styles, a reason for every strong effect, readable type."""
    reg = load()
    r = r or read_json(project / "plan" / "resolved.json", default=None)
    if not r:
        die("no resolved plan; run `director resolve` first")
    sb = read_json(project / "plan" / "storyboard.json", default={})
    fps, dur, ids, out = r["meta"]["fps"], max(r["meta"]["duration"], 1e-6), by_id(reg), []
    pname = (sb.get("meta") or {}).get("profile") or "explainer"
    prof = reg["profiles"].get(pname) or reg["profiles"]["explainer"]
    uses = used(r, reg)

    fl = flashes(r)
    worst = max(((sum(1 for x in fl if t <= x < t + 1.0), t) for t in fl), default=(0, 0))
    lim = reg["rules"]["flashes_per_second_max"]
    out.append(("FAIL", f"{worst[0]} flashes within one second at {fmt_time(worst[1])} (limit {lim}): rapid strobing is unsafe for photosensitive viewers; remove or space them") if worst[0] > lim
               else ("PASS", f"no strobing in the plan ({len(fl)} flash or glitch moments, never more than {max(worst[0], 0)} in a second)"))

    heavy = [u for u in uses if u["weight"] >= 2]
    per_min = len(heavy) / dur * 60
    out.append(("WARN", f"{len(heavy)} strong effects in {dur:.0f}s ({per_min:.1f} a minute; the '{pname}' profile allows about {prof['heavy_per_min']}). Keep the ones that mark a turning point")
               if per_min > prof["heavy_per_min"] * 1.15 and len(heavy) > 3 else ("PASS", f"{len(heavy)} strong effects ({per_min:.1f} a minute) within the '{pname}' profile"))
    hs = sorted(heavy, key=lambda u: u["t"])
    gap = reg["rules"]["min_seconds_between_heavy"]
    piled = [f"{a['what']} + {b['what']} at {fmt_time(a['t'])}" for a, b in zip(hs, hs[1:]) if b["t"] - a["t"] < gap and a["id"] != b["id"] and 3 in (a["weight"], b["weight"])]
    if piled:
        out.append(("WARN", f"strong effects stacked on the same moment: {'; '.join(piled[:4])}"))

    kinds = {(s.get("transition") or {}).get("type") for s in r["spine"]} - {None, "cut"}
    kinds |= {u["id"] for u in uses if u["id"] in ("torn-paper", "whip-pan", "crash-zoom", "mask-transition", "glitch")}
    kinds = {"whip-pan" if k in ("whip", "whip-up") else k for k in kinds}
    out.append(("WARN", f"{len(kinds)} kinds of transition ({', '.join(sorted(kinds))}); '{pname}' videos hold together with {prof['transition_kinds']} or fewer") if len(kinds) > prof["transition_kinds"]
               else ("PASS", f"transitions: {', '.join(sorted(kinds)) or 'cuts only'}"))

    have = {u["id"] for u in uses}
    clash = sorted({" with ".join(sorted((a, b))) for a in have for b in ids.get(a, {}).get("clashes", []) if b in have})
    if clash:
        out.append(("WARN", f"styles that fight each other in one video: {'; '.join(clash)}"))

    loud = [L for L in r["layers"] if L["track"] >= 0 and L["type"] not in QUIET and not L.get("covers")]
    marks = sorted({L["from"] for L in loud})
    peak = max(((sum(1 for L in loud if L["from"] <= f < L["from"] + L["frames"]), f) for f in marks), default=(0, 0))
    cap = prof.get("overlays", reg["rules"]["max_overlays_default"])
    if peak[0] > cap:
        out.append(("WARN", f"{peak[0]} graphics on screen at once at {fmt_time(peak[1] / fps)} (more than {cap} reads as clutter)"))

    no_why = [f"fx {e['type']} at {fmt_time(e['from'] / fps)}" for e in r.get("fx", []) if not e.get("why")]
    no_why += [f"layer {L.get('id', L.get('type'))}" for L in sb.get("layers", []) if ids.get(LAYER_FX.get(L.get("type"), ""), {}).get("weight", 0) >= 3 and not L.get("why")]
    out.append(("WARN", f"effects with no stated reason (add \"why\"): {', '.join(no_why[:8])}") if no_why else ("PASS", "every timed effect states its reason"))

    moments = []
    for t in sorted(s["at"] for s in r["audio"].get("sfx", [])):          # layered hits within 0.4 s are one moment to the ear
        if not moments or t - moments[-1] > 0.4:
            moments.append(t)
    spm = len(moments) / dur * 60
    if spm > prof["sound_moments_per_min"] * 1.1 and len(moments) > 6:
        out.append(("WARN", f"{len(moments)} sound-effect moments ({spm:.0f} a minute; about {prof['sound_moments_per_min']} is the ceiling for '{pname}'): past that they stop being heard as emphasis"))
    sil = r["audio"].get("silence", [])
    if len(sil) > 3 or any(z["dur"] > 1.5 for z in sil):
        out.append(("WARN", f"{len(sil)} deliberate silences, longest {max(z['dur'] for z in sil):.1f}s: silence works when it is rare and short"))

    small = []
    for L in r["layers"]:
        for k in ("size", "labelSize"):
            v = L["props"].get(k)
            if isinstance(v, (int, float)) and v < TEXT_SIZE_MIN and L["type"] not in ("Icon", "IconRow", "Lottie", "Particles", "Annotate"):
                small.append(f"{L['id']} ({k} {v:g})")
    csize = ((r.get("captions") or {}).get("style") or {}).get("size")
    if isinstance(csize, (int, float)) and csize < 44 and r["captions"].get("enabled", True):
        small.append(f"captions (size {csize:g})")
    out.append(("WARN", f"text too small to read on a phone: {', '.join(small[:6])}") if small else ("PASS", "text sizes are readable on a phone"))

    led = read_json(project / "assets" / "ledger.json", default={"assets": []})["assets"]
    blob = json.dumps(r["layers"])
    gen = [a["file"] for a in led if a["file"] in blob and (a.get("provider") in ("generated", "higgsfield", "ai") or "/generated/" in a["file"] or (a.get("licence") or {}).get("code") == "GENERATED")]
    aged = (r.get("grade", {}).get("look") in ("vintage-archival", "super-8")) or any(x["look"] in ("vintage-archival", "super-8") for x in r.get("grade", {}).get("ranges", []))
    if gen and (aged or pname in ("documentary", "investigative")):
        out.append(("WARN", f"generated pictures in a factual video ({', '.join(gen[:4])}): they must not stand in for real events or be aged to look like archive. Use authentic photographs, or label them as illustration"))
    else:
        out.append(("PASS", "no generated picture is presented as a historical record"))
    return out


# ---------------------------------------------------------------------------------------------- measured strobing

def measure_strobing(video: Path) -> dict:
    """Count luminance flashes in a finished file. A flash is a swing of 10% or more of full brightness up and back (or down and back)
    within a third of a second; more than three in any second fails (the general flash threshold used for photosensitive safety)."""
    import re
    import subprocess
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vf", "scale=160:-2,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    ts = [float(x) for x in re.findall(r"pts_time:([\d.]+)", p.stdout)]
    ys = [float(x) / 255 for x in re.findall(r"YAVG=([\d.]+)", p.stdout)]
    n = min(len(ts), len(ys))
    if n < 3:
        return {"frames": n, "flashes": 0, "worst": 0, "at": 0.0}
    fps = (n - 1) / max(ts[n - 1] - ts[0], 1e-6)
    win, hits = max(2, round(fps / 3)), []
    i = 1
    while i < n - 1:
        d = ys[i] - ys[i - 1]
        if abs(d) >= 0.10:                                        # a jump: does it come back within a third of a second?
            back = next((j for j in range(i + 1, min(i + win + 1, n)) if (ys[j] - ys[i]) * d < 0 and abs(ys[j] - ys[i]) >= 0.10), None)
            if back is not None:
                hits.append(ts[i]); i = back; continue
        i += 1
    worst = max(((sum(1 for x in hits if t <= x < t + 1.0), t) for t in hits), default=(0, 0.0))
    return {"frames": n, "flashes": len(hits), "worst": worst[0], "at": round(worst[1], 2)}


# ---------------------------------------------------------------------------------------------- depth planes for 2.5D parallax

def plate(project: Path, file: str) -> tuple[str, str]:
    """Split a photograph into the two planes Parallax needs: the subject as a cut-out the same size as the photo, and a background
    with the subject painted out so nothing ghosts behind it as the planes drift apart. Both inherit the photo's licence."""
    import shutil
    import subprocess
    import cv2
    import numpy as np
    from .assets import register_derived
    src = project / file
    if not src.exists():
        die(f"file not found: {file}")
    tool, code = CACHE / "bin" / "photo_cutout", HOME / "skill" / "styles" / "photo_cutout.swift"
    if not tool.exists() or tool.stat().st_mtime < code.stat().st_mtime:
        if not shutil.which("swiftc"):
            die("the cut-out tool needs macOS with the Swift compiler (xcode-select --install). Without it, supply your own cut-out PNG and use it as Parallax fg")
        tool.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["swiftc", "-O", str(code), "-o", str(tool)], check=True, capture_output=True)
    fg, bg = src.with_name(src.stem + "_fg.png"), src.with_name(src.stem + "_plate.jpg")
    p = subprocess.run([str(tool), str(src), str(fg), "--full"], capture_output=True, text=True)
    if p.returncode or not fg.exists():
        die(f"no clear subject found in {file}: {(p.stderr or p.stdout).strip()[-200:]}")
    img, cut = cv2.imread(str(src)), cv2.imread(str(fg), cv2.IMREAD_UNCHANGED)
    if cut.shape[:2] != img.shape[:2]:                       # the tool caps the long side at 2000 px
        img = cv2.resize(img, (cut.shape[1], cut.shape[0]), interpolation=cv2.INTER_AREA)
    h, w = img.shape[:2]
    k = 900 / max(h, w)
    small = cv2.resize(img, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)
    mask = cv2.resize(cut[:, :, 3], (small.shape[1], small.shape[0]))
    grow = max(3, round(small.shape[1] * 0.025))
    mask = cv2.dilate((mask > 12).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (grow * 2 + 1, grow * 2 + 1)))
    fill = cv2.inpaint(small, mask, 9, cv2.INPAINT_TELEA)
    fill = cv2.GaussianBlur(fill, (0, 0), 6)                  # painted-in areas have no real detail: keep them soft
    fill = cv2.resize(fill, (w, h), interpolation=cv2.INTER_CUBIC)
    m = cv2.GaussianBlur(cv2.resize(mask, (w, h)), (0, 0), max(4, w * 0.008)).astype(np.float32)[:, :, None] / 255
    cv2.imwrite(str(bg), (img * (1 - m) + fill * m).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
    rel = lambda q: q.relative_to(project).as_posix()
    register_derived(project, rel(fg), file, "subject cut out, same frame as the original")
    register_derived(project, rel(bg), file, "subject painted out to make a background plate")
    return rel(fg), rel(bg)


# ---------------------------------------------------------------------------------------------- visual preview tests

SLOT = 3.0

def _preview_plan(img: str, cut: str, vid: str, reg: dict, fg: str, bg: str, chart: str) -> tuple[dict, list[dict]]:
    """One three-second slot per effect. Returns the storyboard and the list of stills to take: {t, label, sheet}."""
    layers, events, looks, shots, n = [], [], [], [], [0]
    def slot(sheet, label, parts, at=(1.5,), base="video", fx=None, look=None):
        t0 = n[0] * SLOT; n[0] += 1
        if base == "video":
            layers.append({"id": f"b{n[0]}", "type": "Video", "at": t0, "dur": SLOT, "track": 1, "enter": {"type": "none"}, "exit": {"type": "none"}, "props": {"src": vid, "startFrom": 4 + (n[0] % 5) * 3, "kenburns": False}})
        elif base == "photo":
            layers.append({"id": f"b{n[0]}", "type": "Image", "at": t0, "dur": SLOT, "track": 1, "enter": {"type": "none"}, "exit": {"type": "none"}, "props": {"src": img, "kenburns": False}})
        elif base:
            layers.append({"id": f"b{n[0]}", "type": "Backdrop", "at": t0, "dur": SLOT, "track": 1, "enter": {"type": "none"}, "exit": {"type": "none"}, "props": {"color": base}})
        for i, p in enumerate(parts):
            off = p.pop("_at", 0)
            layers.append({"id": f"s{n[0]}_{i}", "at": t0 + off, "dur": p.pop("_dur", SLOT - off - 0.02), "track": 20 + i, "enter": p.pop("_enter", {"type": "none"}), "exit": {"type": "none"}, "type": p.pop("type"), **({"why": p.pop("why")} if "why" in p else {}), "props": p})
        for e in fx or []:
            events.append({**e, "at": t0 + e["at"], "why": "preview"})
        if look:
            looks.append({"look": look, "at": t0, "dur": SLOT})
        shots.extend({"t": round(t0 + a, 3), "label": label + (f" {i + 1}" if len(at) > 1 else ""), "sheet": sheet} for i, a in enumerate(at))
    D, F, L, T = "documentary", "fast-cut", "looks", "typography"
    slot(D, "parallax", [{"type": "Parallax", "bg": bg, "fg": fg, "direction": "in", "intensity": 1}], at=(0.05, 2.9), base=None)
    slot(D, "paper-cutout", [{"type": "PaperCutout", "src": cut, "x": 0.5, "y": 0.47, "w": 0.8, "rotate": -4, "tape": True, "label": "the rover"}], base="#d9cfb6")
    slot(D, "torn-paper", [{"type": "PaperWipe", "_at": 1.0, "_dur": 0.8, "direction": "left", "why": "chapter change"}], at=(1.22, 1.4, 1.62), base="photo")
    slot(D, "newspaper", [{"type": "Newspaper", "masthead": "SAMPLE PAGE", "date": "Monday 28 December 2026", "headline": "Placeholder headline for a preview render", "deck": "Real wording only in a real video", "highlight": ["headline", "preview"], "image": img, "pull": "A pull quote sits here"}], at=(2.6,), base="#15171c")
    slot(D, "article-highlight", [{"type": "ArticleHighlight", "text": "This paragraph stands in for a real document. The words that matter are marked as the narrator reaches them, so the viewer reads the evidence for themselves.", "highlight": ["words", "matter", "marked", "evidence"], "cite": "Sample text"}], at=(2.6,), base="#15171c")
    slot(D, "article-highlight scan", [{"type": "ArticleHighlight", "src": img, "boxes": [{"x": 0.1, "y": 0.3, "w": 0.6, "h": 0.05}, {"x": 0.2, "y": 0.62, "w": 0.55, "h": 0.05}], "width": 0.8, "push": 1.15}], at=(2.6,), base="#15171c")
    slot(D, "photocopy", [{"type": "Print", "src": img, "mode": "photocopy"}], base=None)
    slot(D, "halftone", [{"type": "Print", "src": img, "mode": "halftone", "dot": 8}], base=None)
    slot(D, "duotone", [{"type": "Print", "src": img, "mode": "duotone", "ink": "#16324f", "paper": "#f1e6cc", "frame": {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.7}, "rotate": -2}], base="#c9bfa6")
    slot(D, "investigative-board", [{"type": "Board", "title": "Preview case", "surface": "cork", "items": [{"id": "a", "src": img, "x": 0.3, "y": 0.27, "w": 0.4, "label": "Exhibit A"}, {"id": "b", "text": "who sent\nthe signal?", "x": 0.72, "y": 0.42, "w": 0.34},
          {"id": "c", "src": cut, "x": 0.34, "y": 0.62, "w": 0.36, "kind": "clip", "label": "site 2"}, {"id": "d", "text": "check the\ndates", "x": 0.72, "y": 0.72, "w": 0.3, "color": "#ffd6a5"}], "links": [["a", "b"], ["b", "c"], ["c", "d"]]}], at=(2.9,), base=None)
    slot(D, "hand-drawn-annotation", [{"type": "Annotate", "kind": "circle", "target": {"x": 0.3, "y": 0.2, "w": 0.3, "h": 0.14}, "color": "#ffd400"},
          {"type": "Annotate", "kind": "arrow", "target": {"x": 0.42, "y": 0.52, "w": 0.2, "h": 0.1}, "from": {"x": 0.78, "y": 0.78}, "label": "drill site", "color": "#ffffff", "_at": 0.4},
          {"type": "Annotate", "kind": "underline", "target": {"x": 0.1, "y": 0.86, "w": 0.5, "h": 0.02}, "color": "#ff5a5f", "_at": 0.8}], at=(2.5,), base="photo")
    slot(D, "freeze-frame", [{"type": "FreezeFrame", "src": vid, "time": 12, "label": "Airglow", "sub": "seen from the space station"},
          {"type": "Annotate", "kind": "bracket", "target": {"x": 0.12, "y": 0.4, "w": 0.76, "h": 0.14}, "color": "#ffd400", "_at": 0.5}], at=(0.04, 2.2), base=None)
    slot(D, "split-screen", [{"type": "SplitScreen", "panes": [{"src": vid, "startFrom": 3, "label": "Night side"}, {"src": img, "label": "Mars"}, {"src": vid, "startFrom": 20, "label": "Dawn"}]}], base=None)
    for kind in ("iris", "diagonal", "blinds", "split"):
        slot(F, f"mask {kind}", [{"type": "Image", "src": img, "kenburns": False, "_enter": {"type": kind, "dur": 1.0}}], at=(0.22,))
    slot(F, "snap-zoom", [], at=(0.9, 1.3), fx=[{"type": "snapzoom", "at": 1.0, "dur": 0.8, "intensity": 0.9}])
    slot(F, "crash-zoom", [], at=(1.43, 1.5), fx=[{"type": "crashzoom", "at": 1.5, "dur": 0.4, "intensity": 0.8}])
    slot(F, "whip-pan", [], at=(1.4, 1.47, 1.57), fx=[{"type": "whip", "at": 1.5, "dur": 0.4, "intensity": 0.8, "direction": "left"}])
    slot(F, "rgb-split", [], at=(1.04,), fx=[{"type": "rgbsplit", "at": 1.0, "dur": 0.4, "intensity": 0.9}], base="photo")
    slot(F, "glitch", [], at=(1.04, 1.1, 1.17), fx=[{"type": "glitch", "at": 1.0, "dur": 0.4, "intensity": 0.9}], base="photo")
    slot(F, "shake", [], at=(1.04,), fx=[{"type": "shake", "at": 1.0, "dur": 0.5, "intensity": 0.9}], base="photo")
    slot(F, "frame-skip", [], at=(1.2, 1.2334, 1.2667), fx=[{"type": "frameskip", "at": 1.0, "dur": 0.8, "intensity": 0.6}])
    slot(F, "speed-ramp", [{"type": "Video", "src": vid, "startFrom": 2, "kenburns": False, "ramp": [{"t": 0, "speed": 0.5}, {"t": 0.5, "speed": 6}, {"t": 1, "speed": 0.5}]}], at=(2.5,), base=None)
    for name in reg["looks"]:
        if name == "selective-red":
            slot(L, "selective: source", [{"type": "Image", "src": chart, "kenburns": False}], base=None)
            slot(L, name, [{"type": "Image", "src": chart, "kenburns": False}], look=name, base=None)
            continue
        slot(L, name, [], look=name, base="photo" if name in ("monochrome", "bleach-bypass") else "video")
    slot(T, "typewriter", [{"type": "Typewriter", "text": "28 December 2026\nGale crater, Mars", "prefix": "> ", "size": 58, "pos": "lower", "bg": "dim"}], at=(0.8, 2.6))
    slot(T, "scramble-text", [{"type": "Scramble", "lines": ["SIGNAL", "DECODED"], "highlight": ["DECODED"], "dur": 1.2, "font": "Anton", "size": 150, "bg": "dim"}], at=(0.5, 2.0))
    slot(T, "masked-reveal", [{"type": "MaskReveal", "lines": ["CHAPTER", "TWO"], "font": "Anton", "size": 190, "dur": 0.8, "bg": "dim"}], at=(0.2, 0.5, 2.0))
    slot(T, "masked-reveal fill", [{"type": "MaskReveal", "lines": ["MARS"], "font": "Anton", "size": 400, "fill": img, "dur": 0.6, "align": "center"}], at=(2.0,), base="#0b0c10")
    slot(T, "editorial-headline", [{"type": "Headline", "kicker": "Part one", "headline": "The quiet machine that changed the map", "deck": "A standfirst explains why this chapter matters.", "byline": "Preview text", "highlight": ["quiet"], "bg": "paper"}], at=(2.6,), base=None)
    slot(T, "editorial-headline image", [{"type": "Headline", "kicker": "Part two", "headline": "What the rover saw", "highlight": ["rover"], "marker": True, "image": img, "pos": "lower"}], at=(2.6,), base=None)
    total = n[0] * SLOT
    sb = {"meta": {"title": "Effects preview", "platform": "reels", "profile": "fast-cut", "loop": 0.5}, "theme": {"fontHeading": "Montserrat", "accent": "#FFD400"},
          "aroll": [{"id": "all", "gap": total}], "layers": layers, "fx": events, "grade": {"looks": looks}, "captions": {"enabled": False}, "audio": {}}
    shots.append({"t": 0.0, "label": "loop: first frame", "sheet": F}); shots.append({"t": round(total - 1 / 30, 3), "label": "loop: last frame", "sheet": F})
    return sb, shots


def preview(project: Path, scale: float = 0.4) -> list[Path]:
    """Render every effect into labelled contact sheets (docs/effects/) so each can be seen working. The project needs one photo, one cut-out
    PNG and one clip, all in the licence ledger."""
    from PIL import Image, ImageDraw, ImageFont
    from .plan import resolve
    from .render import stills
    reg = load()
    led = [a["file"] for a in read_json(project / "assets" / "ledger.json", default={"assets": []})["assets"]]
    img = next((f for f in led if f.lower().endswith((".jpg", ".jpeg")) and not f.endswith("_plate.jpg") and (project / f).exists()), None)
    cut = next((f for f in led if f.lower().endswith(".png") and not f.endswith("_fg.png") and "/generated/" not in f and (project / f).exists()), None)
    vid = next((f for f in led if f.lower().endswith((".mp4", ".mov")) and (project / f).exists()), None)
    if not (img and cut and vid):
        die("the preview project needs a ledgered photo (.jpg), a cut-out (.png) and a clip (.mp4) in assets/")
    from .assets import register_local
    stem = (project / img).with_suffix("")
    fg, bg = (plate(project, img) if not Path(f"{stem}_plate.jpg").exists() else (Path(f"{stem}_fg.png").relative_to(project).as_posix(), Path(f"{stem}_plate.jpg").relative_to(project).as_posix()))
    chart = project / "assets" / "generated" / "colour_chart.png"
    if not chart.exists():                                     # six plain colours, a skin tone and a brown: a test card for selective colour
        chart.parent.mkdir(parents=True, exist_ok=True)
        cols = ["#d62828", "#2a9d3f", "#1d4ed8", "#f4d000", "#f77f00", "#12a3a3", "#c68e6b", "#7a5230"]
        im = Image.new("RGB", (1080, 1920), "#8a8a8a"); d0 = ImageDraw.Draw(im)
        for i, c in enumerate(cols):
            d0.rectangle([90 + (i % 2) * 470, 120 + (i // 2) * 430, 90 + (i % 2) * 470 + 430, 120 + (i // 2) * 430 + 390], fill=c)
        im.save(chart)
        register_local(project, chart, "ORIGINAL", title="Colour test card")
    sb, shots = _preview_plan(img, cut, vid, reg, fg, bg, chart.relative_to(project).as_posix())
    write_json(project / "plan" / "storyboard.json", sb)
    r = resolve(project)
    if r["errors"]:
        die("preview plan has errors: " + "; ".join(r["errors"][:5]))
    fps = r["meta"]["fps"]
    out = project / "qa" / "stills"
    for old in out.glob("*") if out.exists() else []:
        old.unlink()
    stills(project, [s["t"] for s in shots], scale)
    files = sorted(out.glob("*"))
    byframe = {int("".join(c for c in f.stem if c.isdigit()) or -1): f for f in files}
    dst = HOME / "docs" / "effects"
    dst.mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 20)
    except Exception:
        font = ImageFont.load_default()
    made, missing = [], []
    for sheet in ("documentary", "fast-cut", "looks", "typography"):
        tiles = []
        for s in (x for x in shots if x["sheet"] == sheet):
            f = byframe.get(int(round(s["t"] * fps)))
            if not f:
                missing.append(s["label"]); continue
            tiles.append((s["label"], Image.open(f).convert("RGB")))
        if not tiles:
            continue
        tw = 300; th = round(tw * tiles[0][1].height / tiles[0][1].width); cols = 6; rows = -(-len(tiles) // cols)
        canvas = Image.new("RGB", (cols * tw, rows * (th + 30)), "#101114")
        d = ImageDraw.Draw(canvas)
        for i, (label, im) in enumerate(tiles):
            x, y = (i % cols) * tw, (i // cols) * (th + 30)
            canvas.paste(im.resize((tw - 4, th)), (x + 2, y))
            d.text((x + 6, y + th + 4), label[:30], fill="#ffffff", font=font)
        p = dst / f"{sheet}.jpg"
        canvas.save(p, quality=84)
        made.append(p)
    write_json(project / "qa" / "effects_preview.json", {"shots": shots, "missing": missing, "sheets": [str(p) for p in made]})
    if missing:
        info(f"[effects] no still for: {', '.join(missing)}")
    return made
