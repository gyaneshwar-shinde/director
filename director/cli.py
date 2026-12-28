"""DIRECTOR command line. Every stage is a subcommand so the agent can run, inspect and re-run any step."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .common import HOME, die, info, load_env, project_path, read_json, write_json


def _p(sub, name, help_, project=True):
    sp = sub.add_parser(name, help=help_)
    if project:
        sp.add_argument("project", help="project slug or path")
    return sp


def main(argv=None):
    load_env()
    ap = argparse.ArgumentParser(prog="director", description="DIRECTOR autonomous video production engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="capability matrix: which tools, models, providers and keys are available")
    sub.add_parser("setup", help="install/download everything the pipeline needs (idempotent)")

    sp = _p(sub, "init", "create a project from raw footage", project=False)
    sp.add_argument("slug"); sp.add_argument("--footage", nargs="+", required=True)
    sp.add_argument("--platform", default="reels"); sp.add_argument("--duration", type=float)
    sp.add_argument("--language"); sp.add_argument("--title"); sp.add_argument("--brief"); sp.add_argument("--copy", action="store_true")

    sp = _p(sub, "ingest", "probe footage, build mezzanine + audio"); sp.add_argument("--force", action="store_true")
    sp.add_argument("--max-short", type=int, default=2160)

    sp = _p(sub, "transcribe", "speech to text with word timestamps")
    sp.add_argument("--provider", default="mlx", choices=["mlx", "whispercpp"]); sp.add_argument("--model")
    sp.add_argument("--language"); sp.add_argument("--prompt"); sp.add_argument("--src"); sp.add_argument("--force", action="store_true")

    sp = _p(sub, "retext", "apply corrected/romanised caption text to words (JSON map index->text)")
    sp.add_argument("--src", default="A"); sp.add_argument("--map", required=True)

    sp = _p(sub, "analyze", "sentences, pauses, fillers, retakes, pace, picture stats -> transcript.md")
    sp.add_argument("--pause-min", type=float, default=0.35)

    sp = _p(sub, "faces", "track the speaker's face for reframing"); sp.add_argument("--fps", type=float, default=5.0)
    sp.add_argument("--force", action="store_true")

    sp = _p(sub, "understand", "ingest + transcribe + analyze + faces in one go")
    sp.add_argument("--language"); sp.add_argument("--prompt"); sp.add_argument("--provider", default="mlx"); sp.add_argument("--model")

    sp = _p(sub, "resolve", "validate the storyboard and compute the frame-exact timeline"); sp.add_argument("--plan")

    sp = _p(sub, "audio", "build dialogue/music/sfx stems and the mastered mix")

    sp = _p(sub, "render", "render the video (remotion | lite) and mux the mastered audio")
    sp.add_argument("--engine", default="remotion", choices=["remotion", "lite"])
    sp.add_argument("--draft", action="store_true", help="half-resolution fast preview render")
    sp.add_argument("--range", help="render only seconds A-B (preview a section)")
    sp.add_argument("--name"); sp.add_argument("--no-audio", action="store_true"); sp.add_argument("--concurrency", type=int)
    sp.add_argument("--picture-from", help="sound-only revision: reuse the picture of this earlier render (e.g. v6) and mux the new mix")

    sp = _p(sub, "frames", "render still frames of the plan at given seconds (fast visual check, no full render)")
    sp.add_argument("--at", nargs="+", type=float, required=True); sp.add_argument("--scale", type=float, default=0.5)

    sp = _p(sub, "cover", "render the thumbnail / reel cover"); sp.add_argument("--name", default="cover")

    sp = _p(sub, "qa", "technical + content QA of a render, with contact sheets for visual review")
    sp.add_argument("--render"); sp.add_argument("--no-transcribe", action="store_true")

    sp = _p(sub, "export", "package deliverables: mp4, subtitles, timelines (OTIO/EDL/FCPXML), stems, credits, citations")
    sp.add_argument("--render")

    sp = sub.add_parser("sfx", help="synthesise an original sound effect")
    sp.add_argument("kind"); sp.add_argument("out"); sp.add_argument("--params", default="{}")

    sp = sub.add_parser("music", help="generate an original music bed")
    sp.add_argument("out"); sp.add_argument("--mood", default="documentary"); sp.add_argument("--dur", type=float, default=60)
    sp.add_argument("--bpm", type=float); sp.add_argument("--seed", type=int, default=11); sp.add_argument("--key", type=int, default=57)

    sp = sub.add_parser("sheet", help="timestamped contact sheet of any video (exact frames), for choosing b-roll moments")
    sp.add_argument("file"); sp.add_argument("--every", type=float, default=2.0); sp.add_argument("--start", type=float, default=0); sp.add_argument("--end", type=float)
    sp.add_argument("--out")

    sp = sub.add_parser("beats", help="tempo and beat grid of a music file"); sp.add_argument("file")

    sp = sub.add_parser("library", help="recorded music and sound effects: stock, analyse, choose, fit to a video")
    sp.add_argument("action", choices=["status", "scan", "reanalyse", "add", "browse", "find", "music", "sfx", "auto", "arrange", "use", "show", "remove"])
    sp.add_argument("project", nargs="?")
    sp.add_argument("--q", default=""); sp.add_argument("--kind"); sp.add_argument("--id"); sp.add_argument("--n", type=int, default=5)
    sp.add_argument("--energy", type=float); sp.add_argument("--bpm"); sp.add_argument("--dur", type=float); sp.add_argument("--hit", type=float)
    sp.add_argument("--vocals", action="store_true"); sp.add_argument("--max-dur", type=float); sp.add_argument("--name")
    sp.add_argument("--file"); sp.add_argument("--source"); sp.add_argument("--title", default=""); sp.add_argument("--author", default="")
    sp.add_argument("--tags", default=""); sp.add_argument("--url", default=""); sp.add_argument("--per", type=int, default=4)
    sp.add_argument("--no-trim", action="store_true"); sp.add_argument("--min-dur", type=float); sp.add_argument("--parts", help="JSON list of sections for arrange"); sp.add_argument("--pick", help="exact Mixkit item numbers from `library browse`, comma separated")

    sp = sub.add_parser("effects", help="effects registry: list, show <id>, kit <profile>, check <project>, preview <project>, plate <project> --file photo.jpg")
    sp.add_argument("action", choices=["list", "show", "kit", "check", "preview", "plate"]); sp.add_argument("name", nargs="?"); sp.add_argument("--file")
    sp.add_argument("--family", choices=["documentary", "news", "fast-cut", "filter", "typography", "sound"]); sp.add_argument("--status"); sp.add_argument("--scale", type=float, default=0.4)
    sp = sub.add_parser("trends", help="dated trend registry: list, add, stale")
    sp.add_argument("action", choices=["list", "add", "stale"]); sp.add_argument("--q"); sp.add_argument("--source"); sp.add_argument("--url"); sp.add_argument("--published")
    sp.add_argument("--techniques", nargs="+"); sp.add_argument("--categories", nargs="+"); sp.add_argument("--evidence"); sp.add_argument("--evidence-type", default="editorial opinion")
    sp.add_argument("--notes"); sp.add_argument("--days", type=int, default=120)
    sp = sub.add_parser("news", help="news and archive research: search sources, keep the evidence file, check the plan against it")
    sp.add_argument("action", choices=["sources", "queries", "search", "add", "confirm", "classify", "verify", "check", "manifest", "list"])
    sp.add_argument("project", nargs="?"); sp.add_argument("--q"); sp.add_argument("--providers"); sp.add_argument("--limit", type=int, default=8)
    sp.add_argument("--from", dest="date_from"); sp.add_argument("--to", dest="date_to"); sp.add_argument("--country"); sp.add_argument("--claim")
    sp.add_argument("--hit", type=int); sp.add_argument("--url"); sp.add_argument("--publisher"); sp.add_argument("--date"); sp.add_argument("--headline")
    sp.add_argument("--kind", default="article"); sp.add_argument("--quote"); sp.add_argument("--timestamp"); sp.add_argument("--asset"); sp.add_argument("--class", dest="media_class")
    sp.add_argument("--licence"); sp.add_argument("--attribution"); sp.add_argument("--primary", action="store_true"); sp.add_argument("--note"); sp.add_argument("--id"); sp.add_argument("--manual")

    sp = sub.add_parser("assets", help="search / preview / fetch licensed media; manage the licence ledger")
    sp.add_argument("action", choices=["search", "fetch", "ledger", "providers", "add", "manifest"])
    sp.add_argument("project", nargs="?"); sp.add_argument("--q"); sp.add_argument("--kind", default="video", choices=["video", "image", "audio", "lottie"])
    sp.add_argument("--providers"); sp.add_argument("--limit", type=int, default=8); sp.add_argument("--orientation")
    sp.add_argument("--id", nargs="+"); sp.add_argument("--allow-sa", action="store_true"); sp.add_argument("--sheet", action="store_true")
    sp.add_argument("--file"); sp.add_argument("--licence"); sp.add_argument("--source"); sp.add_argument("--author"); sp.add_argument("--title")
    sp.add_argument("--max-height", type=int, default=1080)
    sp.add_argument("--topic", choices=["general", "history", "art", "space", "science", "medicine", "nature"], help="images: which family of libraries to search (guessed from --q when omitted)")
    sp.add_argument("--licence-name"); sp.add_argument("--licence-url")

    sp = sub.add_parser("icons", help="find a Lucide icon by meaning")
    sp.add_argument("--q", nargs="+", required=True); sp.add_argument("--limit", type=int, default=10)

    sp = sub.add_parser("research", help="scholarly / reference lookups and the claims ledger")
    sp.add_argument("action", choices=["papers", "wiki", "worldbank", "doi", "check", "cite"])
    sp.add_argument("project", nargs="?"); sp.add_argument("--q"); sp.add_argument("--limit", type=int, default=6)
    sp.add_argument("--country"); sp.add_argument("--indicator"); sp.add_argument("--doi"); sp.add_argument("--year-from", type=int)

    sp = sub.add_parser("reference", help="analyse a reference video's editing style (URL or file)")
    sp.add_argument("source"); sp.add_argument("--project"); sp.add_argument("--name"); sp.add_argument("--max-seconds", type=float, default=180)
    sp.add_argument("--no-transcribe", action="store_true")

    sp = sub.add_parser("profile", help="persistent creative memory")
    sp.add_argument("action", choices=["show", "set", "learn", "history"]); sp.add_argument("key", nargs="?"); sp.add_argument("value", nargs="?")
    sp.add_argument("--verdict", choices=["liked", "rejected", "correction", "note"], default="note"); sp.add_argument("--project")
    sp.add_argument("--area")

    sp = _p(sub, "matte", "person segmentation matte (Apple Vision) for background removal / text-behind-subject")
    sp.add_argument("--src", default="A"); sp.add_argument("--range"); sp.add_argument("--quality", default="balanced")

    sp = _p(sub, "stabilize", "stabilise a source with vid.stab (rewrites the mezzanine)")
    sp.add_argument("--src", default="A"); sp.add_argument("--smoothing", type=int, default=12)

    a = ap.parse_args(argv)
    cmd = a.cmd

    if cmd == "doctor":
        from .doctor import doctor
        doctor(); return
    if cmd == "setup":
        from .doctor import setup
        setup(); return
    if cmd == "init":
        from .project import init
        p = init(a.slug, a.footage, a.platform, a.duration, a.language, a.title, a.copy, a.brief)
        print(p); return
    if cmd == "sfx":
        from .sound import make_sfx
        print(make_sfx(a.kind, Path(a.out), **json.loads(a.params))); return
    if cmd == "music":
        from .sound import music_bed
        meta = music_bed(Path(a.out), a.mood, a.dur, a.bpm, a.key, a.seed)
        write_json(Path(a.out).with_suffix(".json"), meta)
        print(json.dumps({k: v for k, v in meta.items() if k != "beats"})); return
    if cmd == "effects":
        from . import effects as fxm
        if a.action == "list":
            fxm.show_list(a.family, a.status); return
        if a.action == "show":
            fxm.show_one(a.name or ""); return
        if a.action == "kit":
            fxm.kit(a.name); return
        from .common import PROJECTS
        proj = PROJECTS / (a.name or "")
        if not (proj / "project.json").exists():
            raise SystemExit(f"no such project: {a.name}")
        if a.action == "check":
            res = fxm.check(proj)
            for level, msg in res:
                print(f"{level:<5} {msg}")
            raise SystemExit(1 if any(l == "FAIL" for l, _ in res) else 0)
        if a.action == "plate":
            print("cut-out: %s\nbackground: %s" % fxm.plate(proj, a.file or "")); return
        for p_ in fxm.preview(proj, a.scale):
            print(p_)
        return
    if cmd == "trends":
        from . import trends as tr
        if a.action == "list":
            tr.show(a.q); return
        if a.action == "add":
            print(json.dumps(tr.add(a.source, a.url, a.techniques or [], a.categories or [], a.evidence, a.evidence_type, a.published, a.notes), indent=1)); return
        old = tr.stale(a.days)
        print(f"{len(old)} entries older than {a.days} days" + (": re-check them against their source before relying on them" if old else ""))
        for e in old:
            print(f"  {e['observed']}  {e['source']}  {e['url']}")
        return
    if cmd == "sheet":
        from .common import media_info
        from .qa import _sheet
        end = a.end or media_info(a.file)["duration"]
        n = int((end - a.start) / a.every)
        times = [round(a.start + i * a.every, 2) for i in range(min(n, 60))]
        out = Path(a.out) if a.out else Path(a.file).with_suffix(".sheet.jpg")
        print(_sheet(Path(a.file), out, times, cols=6, tile_w=256)); return
    if cmd == "beats":
        from .sound import beats
        print(json.dumps(beats(Path(a.file)))); return
    if cmd == "library":
        from .musiclib_cli import cli as library_cli
        library_cli(a); return
    if cmd == "news":
        from .news import cli as news_cli
        news_cli(a); return
    if cmd == "assets":
        from .assets import cli as assets_cli
        assets_cli(a); return
    if cmd == "icons":
        from .icons import cli as icons_cli
        icons_cli(a); return
    if cmd == "research":
        from .research import cli as research_cli
        research_cli(a); return
    if cmd == "reference":
        from .reference import analyse
        analyse(a.source, project_path(a.project) if a.project else None, a.name, a.max_seconds, not a.no_transcribe); return
    if cmd == "profile":
        from .profile import cli as profile_cli
        profile_cli(a); return

    project = project_path(a.project)
    if cmd == "ingest":
        from .project import ingest
        pj = ingest(project, a.max_short, a.force)
        for k, s in pj["sources"].items():
            print(k, json.dumps({x: s.get(x) for x in ("width", "height", "fps", "duration")}), json.dumps(s["info"]))
    elif cmd == "transcribe":
        from .transcribe import transcribe
        transcribe(project, a.src, a.provider, a.model, a.language, a.prompt, a.force)
    elif cmd == "retext":
        from .transcribe import retext
        retext(project, a.src, read_json(a.map))
    elif cmd == "analyze":
        from .analyze import analyze
        r = analyze(project, a.pause_min)
        for k, v in r["sources"].items():
            print(k, json.dumps(v["stats"]))
    elif cmd == "faces":
        from .faces import run_faces
        run_faces(project, a.fps, a.force)
    elif cmd == "understand":
        from .analyze import analyze
        from .faces import run_faces
        from .project import ingest
        from .transcribe import transcribe
        ingest(project)
        transcribe(project, None, a.provider, a.model, a.language, a.prompt)
        run_faces(project)
        r = analyze(project)
        for k, v in r["sources"].items():
            print(k, json.dumps(v["stats"]))
        print(f"Read: {project / 'work' / 'transcript.md'}")
    elif cmd == "resolve":
        from .plan import report, resolve
        r = resolve(project, Path(a.plan) if a.plan else None)
        print(report(project, r))
        if r["errors"]:
            sys.exit(2)
    elif cmd == "audio":
        from .audio import build
        from .plan import resolve
        r = resolve(project)
        if r["errors"]:
            die("plan has errors; run: director resolve")
        print(json.dumps(build(project, r), indent=2))
    elif cmd == "render":
        from .render import render
        print(render(project, engine=a.engine, draft=a.draft, rng=a.range, name=a.name, with_audio=not a.no_audio, concurrency=a.concurrency, picture_from=a.picture_from))
    elif cmd == "frames":
        from .render import stills
        for p in stills(project, a.at, a.scale):
            print(p)
    elif cmd == "cover":
        from .render import cover
        print(cover(project, a.name))
    elif cmd == "qa":
        from .qa import qa
        rep = qa(project, a.render, transcribe_check=not a.no_transcribe)
        sys.exit(0 if rep["verdict"] != "FAIL" else 3)
    elif cmd == "export":
        from .export import export
        print(export(project, a.render))
    elif cmd == "matte":
        from .matte import matte
        print(matte(project, a.src, a.range, a.quality))
    elif cmd == "stabilize":
        from .matte import stabilize
        print(stabilize(project, a.src, a.smoothing))


if __name__ == "__main__":
    main()
