"""`director library ...`: the command-line face of musiclib and its sources."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from . import musiclib as ml
from .common import die, project_path


def cli(a):
    act = a.action
    # `director library music --q ...` has no project; argparse puts a stray first word in a.project
    if act == "status":
        items = ml.load()["items"]
        c = Counter((i["kind"], i["source"]) for i in items)
        if not items:
            print("The audio library is empty. Fill it with:  director library find --kind music --q '<mood words>'   (Mixkit)   or drop files in library/audio/inbox/<source>/ and run  director library scan")
        for (kind, src), n in sorted(c.items()):
            print(f"{n:4d}  {kind:5}  {src}")
        mus = [i for i in items if i["kind"] == "music"]
        if mus:
            voc = sum(1 for i in mus if (i["features"].get("vocals") or {}).get("vocals"))
            print(f"music: {len(mus)} tracks, {sum(i['features']['duration'] for i in mus) / 60:.0f} min, {voc} with vocals (excluded unless --vocals)")
        print(f"inbox: {ml.LIB / 'inbox'}")
        return
    if act == "reanalyse":
        print(f"re-analysed {ml.reanalyse(a.kind)} file(s)")
        return
    if act == "scan":
        got = ml.scan()
        print(f"filed {len(got)} file(s)")
        return
    if act == "add":
        if not (a.file and a.kind in ("music", "sfx") and a.source):
            die("--file, --kind music|sfx and --source required (sources: " + ", ".join(ml.SOURCES) + ")")
        it = ml.add(Path(a.file), a.kind, a.source, a.title, a.author, [t for t in a.tags.split(",") if t], a.url)
        print(json.dumps({k: it[k] for k in ("id", "path", "licence")}))
        return
    if act == "browse":
        from .audiosources import browse
        for c in browse(a.kind or die("--kind music|sfx required"), a.q or die("--q required")):
            print(f"{c['pid']:>5}  {c['title']}" + (f" - {c['author']}" if c["author"] else "") + f"  {c['duration']}s  {','.join(c['tags'][:8])}")
        return
    if act == "find":
        from .audiosources import find
        got = find(a.kind or die("--kind music|sfx required"), a.q, a.n, a.min_dur, a.max_dur, pids=a.pick.split(",") if a.pick else None)
        print(f"added {len(got)} to the library: " + ", ".join(i["id"] for i in got))
        return
    if act == "music":
        bpm = tuple(float(v) for v in a.bpm.split("-")) if a.bpm else None
        res = ml.pick_music(a.q, a.energy, bpm, a.dur, a.vocals, a.n)
        if not res:
            print("no music in the library matches (director library status)")
        for r in res:
            print(f"{r['score']:5.2f}  {r['id']}  | {r['duration']:.0f}s {r['bpm'] or '?'} bpm energy {r['energy']} | {r['title']}" + (f" - {r['author']}" if r["author"] else "")
                  + ("  [CREDIT REQUIRED]" if r["attribution_required"] else "") + f"\n       {'; '.join(r['why'])}")
        return
    if act == "sfx":
        res = ml.pick_sfx(a.kind or "", a.q, a.n, a.max_dur)
        if not res:
            print("no sound effect in the library matches (director library status)")
        for r in res:
            print(f"{r['score']:5.2f}  {r['id']}  | {r['duration']:.2f}s, loudest at {r['peak_at']}s | {r['title']} | {', '.join(r['tags'][:6])}")
        return
    if act == "remove":
        print("removed" if ml.remove(a.id or die("--id required")) else "not found")
        return
    if act == "show":
        it = ml.get(a.id or die("--id required"))
        f = dict(it["features"]); f.pop("beats", None)
        print(json.dumps({**{k: v for k, v in it.items() if k != "features"}, "features": f, "file": str(ml.LIB / it["path"])}, indent=1))
        return
    if act == "auto":
        project = project_path(a.project or die("project required"))
        if not (a.q and a.dur):
            die("--q (brief words) and --dur (video length) required; --hit puts the music's lift on a moment")
        res = ml.auto(project, a.q, a.dur, a.hit, a.energy, a.n, a.name or "bed", vocals=a.vocals)
        for r in res["ranking"]:
            print(f"{r['total']:.2f}  {r['id']:34} brief {r['brief_match']:.2f}  edit {r['edit']:.2f}  | {r['strategy']}")
        print(json.dumps({k: v for k, v in res.items() if k != "ranking"}, indent=1))
        return
    if act == "arrange":
        project = project_path(a.project or die("project required"))
        if not (a.id and a.parts and a.dur):
            die("--id, --dur and --parts '[{\"from\":58.0,\"to\":88,\"at\":11.2}, ...]' required")
        print(json.dumps(ml.arrange(project, a.id, json.loads(a.parts), a.dur, a.name or "arranged"), indent=1))
        return
    if act == "use":
        project = project_path(a.project or die("project required"))
        it = ml.get(a.id or die("--id required"))
        if it["kind"] == "music":
            if not a.dur:
                die("--dur (length of the video, seconds) required for music")
            print(json.dumps(ml.use_music(project, a.id, a.dur, a.hit, a.name), indent=1))
        else:
            print(json.dumps(ml.use_sfx(project, a.id, a.name, not a.no_trim), indent=1))
        return
