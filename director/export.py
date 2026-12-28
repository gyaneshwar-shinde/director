"""Deliverables: publish-ready MP4, subtitles, cover, audio stems, portable editing timelines (OTIO, EDL,
FCPXML, FCP7 XML for Premiere), research citations, licence ledger and credits, and the plan itself."""
from __future__ import annotations

import shutil
from pathlib import Path

from .common import fmt_time, info, media_info, now_iso, read_json, write_json


def timeline(project: Path, r: dict, outdir: Path) -> dict:
    import opentimelineio as otio
    T, TR = otio.opentime.RationalTime, otio.opentime.TimeRange
    fps = r["meta"]["fps"]
    pj = read_json(project / "project.json")
    rt = lambda sec: T(round(sec * fps), fps)
    tl = otio.schema.Timeline(name=r["meta"]["title"], global_start_time=T(0, fps))
    v1 = otio.schema.Track(name="A-roll", kind=otio.schema.TrackKind.Video)
    a1 = otio.schema.Track(name="Dialogue", kind=otio.schema.TrackKind.Audio)

    def ref(path: Path):
        try:
            d = media_info(path)["duration"]
        except Exception:
            d = 0
        return otio.schema.ExternalReference(target_url=path.resolve().as_uri(), available_range=TR(T(0, fps), rt(d)))

    for s in r["spine"]:
        dur = T(s["frames"], fps)
        if s["kind"] == "gap":
            v1.append(otio.schema.Gap(source_range=TR(T(0, fps), dur)))
            a1.append(otio.schema.Gap(source_range=TR(T(0, fps), dur)))
            continue
        raw = Path(pj["sources"][s["src"]]["original"])
        for tr in (v1, a1):
            c = otio.schema.Clip(name=str(s["id"]), media_reference=ref(raw),
                                 source_range=TR(rt(s["srcIn"]), T(round(s["frames"] * s["speed"]), fps)))
            if abs(s["speed"] - 1) > 1e-3:
                c.effects.append(otio.schema.LinearTimeWarp(time_scalar=s["speed"]))
            if s.get("note"):
                c.metadata["director"] = {"note": s["note"]}
            tr.append(c)

    def placed(name, kind, items):
        tr = otio.schema.Track(name=name, kind=kind)
        cur = 0
        for start, frames, clipname, path, offset in sorted(items, key=lambda i: i[0]):
            if start < cur:
                continue        # overlapping items on one track are kept as markers only
            if start > cur:
                tr.append(otio.schema.Gap(source_range=TR(T(0, fps), T(start - cur, fps))))
            tr.append(otio.schema.Clip(name=clipname, media_reference=ref(project / path), source_range=TR(rt(offset), T(frames, fps))))
            cur = start + frames
        return tr

    broll = [(L["from"], L["frames"], L["id"], L["props"]["src"], float(L["props"].get("startFrom", 0)))
             for L in r["layers"] if L["type"] in ("Video", "Image") and isinstance(L["props"].get("src"), str)]
    tl.tracks.append(v1)
    if broll:
        tl.tracks.append(placed("B-roll", otio.schema.TrackKind.Video, broll))
    for L in r["layers"]:
        if L["type"] not in ("Video", "Image"):
            v1.markers.append(otio.schema.Marker(name=f"{L['type']}: {L['id']}", marked_range=TR(T(L["from"], fps), T(L["frames"], fps)),
                                                 color=otio.schema.MarkerColor.YELLOW, metadata={"director": {"props": L["props"]}}))
    tl.tracks.append(a1)
    total = r["meta"]["durationInFrames"]
    music = [(round(m["at"] * fps), max(round((m["until"] - m["at"]) * fps), 1), Path(m["path"]).stem, m["path"], float(m.get("offset", 0))) for m in r["audio"]["music"]]
    if music:
        tl.tracks.append(placed("Music", otio.schema.TrackKind.Audio, music))
    sfx = []
    for s in r["audio"]["sfx"]:
        try:
            d = media_info(project / s["path"])["duration"]
        except Exception:
            d = 1
        sfx.append((round(s["at"] * fps), max(min(round(d * fps), total - round(s["at"] * fps)), 1), Path(s["path"]).stem, s["path"], 0.0))
    if sfx:
        tl.tracks.append(placed("SFX", otio.schema.TrackKind.Audio, sfx))

    outdir.mkdir(parents=True, exist_ok=True)
    res = {}
    p = outdir / "timeline.otio"
    otio.adapters.write_to_file(tl, str(p))
    back = otio.adapters.read_from_file(str(p))
    res["otio"] = {"path": str(p), "tracks": len(back.tracks), "clips": len(list(back.find_clips())), "note": "DaVinci Resolve: File > Import > Timeline"}
    simple = otio.schema.Timeline(name=tl.name)
    simple.tracks.append(v1.deepcopy())
    for fmt, adapter, target in (("edl", "cmx_3600", simple), ("fcpxml", "fcpx_xml", tl), ("xml", "fcp_xml", tl)):
        try:
            q = outdir / f"timeline.{fmt}"
            otio.adapters.write_to_file(target, str(q), adapter_name=adapter, **({"rate": fps} if adapter == "cmx_3600" else {}))
            res[fmt] = {"path": str(q), "bytes": q.stat().st_size}
        except Exception as e:
            res[fmt] = {"error": str(e)[:200]}
    return res


def export(project: Path, render: str | None = None) -> Path:
    from .assets import credits, ledger_path
    from .captions import export as cap_export
    from .qa import _latest
    from .research import citations
    video = Path(render) if render else _latest(project)
    if not video or not video.exists():
        raise SystemExit("no render to export")
    rpath = video.with_name(f"{video.stem}.resolved.json")
    r = read_json(rpath if rpath.exists() else project / "plan" / "resolved.json")
    pj = read_json(project / "project.json")
    out = project / "deliverables"
    out.mkdir(exist_ok=True)
    slug = f"{pj['slug']}_{r['meta']['platform']}_{r['meta']['width']}x{r['meta']['height']}"
    final = out / f"{slug}.mp4"
    shutil.copy2(video, final)
    manifest = {"created": now_iso(), "title": r["meta"]["title"], "video": final.name, "source_render": video.name, "duration": r["meta"]["duration"]}
    manifest["subtitles"] = [p.name for p in cap_export(r, out, f"{slug}")]
    tl = timeline(project, r, out / "timeline")
    manifest["timelines"] = {k: (Path(v["path"]).name if "path" in v else v) for k, v in tl.items()}
    stems = out / "audio"
    stems.mkdir(exist_ok=True)
    for k in ("dialogue", "music", "sfx", "final"):
        src = project / "work" / "mix" / f"{k}.wav"
        if src.exists():
            shutil.copy2(src, stems / f"{k}.wav")
    manifest["audio_stems"] = sorted(p.name for p in stems.glob("*.wav"))
    # A second master with no music: for posting with a trending sound added inside the Instagram / TikTok app.
    # Those songs are licensed only inside the apps, so they can never be mixed into the file here.
    mixd = project / "work" / "mix"
    if r["audio"]["music"] and (mixd / "dialogue.wav").exists() and (mixd / "sfx.wav").exists():
        from .audio import loudnorm
        from .common import ff, platforms
        preset = platforms()[r["meta"]["platform"]]
        pre, nm = mixd / "no_music_pre.wav", mixd / "no_music.wav"
        ff(["-i", mixd / "dialogue.wav", "-i", mixd / "sfx.wav", "-filter_complex", "[0:a][1:a]amix=inputs=2:normalize=0[a]", "-map", "[a]", "-c:a", "pcm_s24le", pre])
        loudnorm(pre, nm, preset["lufs"], preset["true_peak"])
        alt = out / f"{slug}_no_music.mp4"
        ff(["-i", video, "-i", nm, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", preset["audio_bitrate"], "-ar", "48000",
            "-shortest", "-movflags", "+faststart", alt])
        pre.unlink(missing_ok=True)
        manifest["video_no_music"] = alt.name
    (out / "credits.txt").write_text(credits(project, r))
    if ledger_path(project).exists():
        shutil.copy2(ledger_path(project), out / "licence_ledger.json")
        from .assets import manifest as asset_manifest
        shutil.copy2(asset_manifest(project), out / "asset_manifest.csv")
        from .news import evidence as news_evidence, manifest as evidence_manifest
        if news_evidence(project):                                  # every headline, clip and document shown, tied to its claim, source and licence
            shutil.copy2(evidence_manifest(project), out / "evidence_manifest.csv")
    if (project / "research" / "claims.json").exists():
        (out / "citations.md").write_text(citations(project))
        shutil.copy2(project / "research" / "claims.json", out / "claims.json")
    plan_dir = out / "project"
    plan_dir.mkdir(exist_ok=True)
    for f in ("plan/storyboard.json", "plan/resolved.json"):
        if (project / f).exists():
            shutil.copy2(project / f, plan_dir / Path(f).name)
    if any((project / "custom").glob("*.tsx")):
        shutil.copytree(project / "custom", plan_dir / "custom_components", dirs_exist_ok=True)
    used = sorted(set(L["props"]["src"] for L in r["layers"] if isinstance(L["props"].get("src"), str)) | {m["path"] for m in r["audio"]["music"] + r["audio"]["sfx"]})
    manifest["assets_used"] = used
    post = r.get("post") or read_json(project / "plan" / "storyboard.json", default={}).get("post")
    if post:
        txt = [post.get("title", ""), "", post.get("description", ""), "", " ".join(post.get("hashtags", [])), "", (out / "credits.txt").read_text()]
        if manifest.get("video_no_music"):
            beats_file = (project / r["audio"]["music"][0]["path"]).with_suffix(".json")
            bpm = read_json(beats_file, default={}).get("bpm") if beats_file.exists() else None
            txt += ["", "TO POST WITH A TRENDING SOUND", f"Upload {manifest['video_no_music']} (voice and effects, no music), then add the sound in the app's own audio picker.",
                    "Set the app's sound volume to about 10-20% and the original audio to 100% so the voice stays on top."
                    + (f" The edit was cut to music at {bpm:.0f} bpm; a sound near that tempo (or half/double) will sit best." if bpm else ""),
                    "Business and branded accounts: use only sounds the app marks as cleared for commercial use."]
        (out / "post.txt").write_text("\n".join(txt))
    cov = out / "cover.jpg"
    manifest["cover"] = cov.name if cov.exists() else None
    qa_rep = project / "qa" / video.stem / "report.json"
    if qa_rep.exists():
        q = read_json(qa_rep)
        manifest["qa"] = {"verdict": q["verdict"], "issues": [c for c in q["checks"] if c["level"] != "PASS"]}
        shutil.copy2(project / "qa" / video.stem / "report.md", out / "qa_report.md")
    write_json(out / "manifest.json", manifest)
    info(f"[export] deliverables in {out}")
    return out
