#!/usr/bin/env python3
"""Sestaví data pro mapu řízení (marze.algotech.info/kernel) z exportu webu porad.

python3 build.py --items items.txt --meetings meetings.txt --metrics metrics.txt --vto vto.txt \
                 --web <odkaz na web porad> --out data.json

Vstupy = soubory z db_list(as_file=true): jeden JSON objekt na řádek (id, data, …). Nic se neopisuje ručně.
Výstup je NEŠIFROVANÝ – do repa patří až po zašifrování (tools/encrypt_for_web.py).
"""
import argparse, json, re, sys
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

PRAHA = ZoneInfo("Europe/Prague")
# Úkol nebo rozhodnutí zapsané u bodu agendy, který celý patří k jednomu kameni.
BOD_KAMEN = {"b21p": "rock-2", "b21u": "rock-3", "b21s": "rock-1"}
KIND = {"rock": "kamen", "issue": "problem", "todo": "ukol", "dec": "rozhodnuti"}


def load(path):
    out = []
    for line in open(path, encoding="utf-8"):
        if not line.strip():
            continue
        d = json.loads(line)
        if "id" in d and isinstance(d.get("data"), dict):
            out.append((d["id"], d["data"]))
    return out


def iso(txt, created):
    """'3. 2. 2027' / '31.12.2026' / '11. 12.' → RRRR-MM-DD, jinak ''."""
    m = re.fullmatch(r"\s*(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})?\s*", txt or "")
    if not m:
        return txt if re.fullmatch(r"\d{4}-\d\d-\d\d", txt or "") else ""
    y = int(m[3]) if m[3] else datetime.fromtimestamp((created or 0) / 1000, PRAHA).year
    return f"{y:04d}-{int(m[2]):02d}-{int(m[1]):02d}"


ap = argparse.ArgumentParser()
for a in ("items", "meetings", "metrics", "vto", "web", "out"):
    ap.add_argument("--" + a, required=True)
a = ap.parse_args()

raw = load(a.items)
byid = dict(raw)
rocks = {i for i, d in raw if d.get("kind") == "rock"}


def rock_of(d, seen=()):
    """Vrátí (kámen, způsob určení)."""
    if d.get("rockId") in rocks:
        return d["rockId"], "primo"
    p = d.get("issueId")
    if p in byid and p not in seen:
        r, _ = rock_of(byid[p], (*seen, p))
        if r:
            return r, "problem"
    r = BOD_KAMEN.get(d.get("point"))
    if d.get("kind") in ("todo", "dec") and r in rocks:
        return r, "agenda"
    return "", ""


items, skipped = [], 0
for i, d in raw:
    k = KIND.get(d.get("kind"))
    if not k or not (d.get("text") or "").strip():
        skipped += 1
        continue
    r, via = ("", "") if k == "kamen" else rock_of(d)
    cm = d.get("cmt") or {}
    x = {"id": i, "k": k, "t": d["text"].strip(), "o": d.get("owner") or "", "s": d.get("status") or "",
         "d": iso(d.get("dueMid") or d.get("due"), d.get("createdAt")), "r": r, "via": via, "by": d.get("by") or "",
         "p": d.get("issueId") or "", "m": d.get("mergedInto") or "", "c": d.get("createdAt") or 0,
         "hot": d.get("detail") or "", "h": d.get("hist") or {}, "cm": cm[max(cm)] if cm else "",
         "n": d.get("order") or 0, "x": d.get("misses") or 0, "pr": d.get("prio") or 0}
    items.append({kk: v for kk, v in x.items() if v or kk in ("id", "k", "t")})
items.sort(key=lambda x: (x.get("n", 0), x.get("c", 0)))

mt = sorted((d for _, d in load(a.meetings)), key=lambda d: d["date"])
today = datetime.now(PRAHA).date().isoformat()
nxt = next((d for d in mt if not d.get("closedAt") and d["date"] >= today), None)
met = []
for _, d in sorted(load(a.metrics), key=lambda x: x[1].get("order", 0)):
    v = {k: x for k, x in (d.get("vals") or {}).items() if x not in ("", None)}
    met.append({"n": d["name"], "o": d.get("owner", ""), "u": d.get("unit", ""), "g": d.get("goal", ""),
                "v": v[max(v)] if v else ""})
out = {"stav": datetime.now(PRAHA).isoformat(timespec="minutes"), "web": a.web, "items": items,
       "porady": [{k: d[k] for k in ("date", "time", "n", "l10", "todoRate", "topic") if k in d} for d in mt],
       "dalsi": nxt and nxt["date"], "cisla": met,
       "navrhy": sum(1 for _, d in load(a.vto) if d.get("done"))}
cnt = {k: sum(1 for x in items if x["k"] == k) for k in KIND.values()}
print("OK –", cnt, f"| přeskočeno {skipped} | porad {len(mt)} | čísel {len(met)}")
if not cnt["kamen"] or not cnt["problem"]:
    sys.exit("CHYBA: chybí kameny nebo problémy, NEPUBLIKOVAT")
if len(items) + skipped != len(raw):
    sys.exit("CHYBA: počty nesedí")
json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
