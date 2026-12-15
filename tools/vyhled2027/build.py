#!/usr/bin/env python3
"""Sestaví HTML modelu EBITDA 2027 (marze.algotech.info/vyhled2027).

python3 build.py --config cfg.json --alg alg.json --myc myc.json --pot p1.json [p2.json ...] --stav "15. 12. 2026" --out out.html

alg/myc: CRM RC_RevenueCosts 2027, skupiny měsíc × typ × stav (bez Closed Lost), metrika sum value_c.
pot:     Algotech, stav Potential, skupiny název milníku × obchodník × typ × měsíc, sum value_c (všechny stránky).
Soubory mohou být celá odpověď konektoru ({"result": "..."}), objekt s "rows" nebo jen pole rows.
cfg:     ruční předpoklady nákladů (JSON, smí mít markdown escapy z Google Docs).
"""
import argparse, json, re, os, sys

ZAV = {"Invoiced", "Closed Won", "Accrual", "Before close"}

def rows(path):
    s = open(path, encoding="utf-8").read().strip()
    j = json.JSONDecoder().raw_decode(s)[0]
    if isinstance(j, dict) and "result" in j:
        j = json.JSONDecoder().raw_decode(j["result"].strip())[0]
    if isinstance(j, dict):
        if j.get("truncated") and "--allow-truncated" not in sys.argv:
            print(f"POZOR {path}: truncated=true (chybí další stránka?)")
        j = j["rows"]
    return j

def k(r, name):
    for key in (f"im_invoicingmilestones_rc_revenuecosts_1_{name}_key", f"im_invoicingmilestones_rc_revenuecosts_1_{name}"):
        if key in r: return r[key]
    raise KeyError(name)

def agg(rs):
    rev, cost, pot = [0.0]*12, [0.0]*12, [0.0]*12
    for r in rs:
        i = int(r["date_c_month"][5:7]) - 1
        t, st, v = k(r, "type_c"), k(r, "stage_c"), float(r["sum_value_c"])
        rev_t = t in ("revenue", "Výnosový")
        if st in ZAV:
            (rev if rev_t else cost)[i] += v
        elif st == "Potential":
            pot[i] += v if rev_t else -v
    return [round(x) for x in rev], [round(x) for x in cost], [round(x) for x in pot]

def deals(files):
    seen = {}
    for f in files:
        for r in rows(f):
            key = (r["im_invoicingmilestones_rc_revenuecosts_1_name"], r.get("assigned_user_link_full_name") or "",
                   k(r, "type_c"), r["date_c_month"])
            seen[key] = float(r["sum_value_c"])
    out = {}
    for (n, u, t, mo), v in seen.items():
        parts = [p.strip() for p in n.split(" - ")]
        name = " – ".join(parts[:2]) if len(parts) > 1 else n
        d = out.setdefault(name, {"n": name, "u": u, "m": [0.0]*12, "ms": set()})
        d["m"][int(mo[5:7]) - 1] += v if t in ("revenue", "Výnosový") else -v
        d["ms"].add(n)
    res = [{"n": d["n"], "u": d["u"], "k": len(d["ms"]), "m": [round(x) for x in d["m"]]} for d in out.values()]
    res.sort(key=lambda x: -sum(x["m"]))
    return res, len(seen)

def load_cfg(p):
    s = open(p, encoding="utf-8").read()
    s = re.sub(r'\\([\[\]\-_*#!<>&~.+()])', r'\1', s)
    return json.JSONDecoder().raw_decode(s[s.index("{"):])[0]

ap = argparse.ArgumentParser()
ap.add_argument("--config", required=True); ap.add_argument("--alg", required=True); ap.add_argument("--myc", required=True)
ap.add_argument("--pot", nargs="+", required=True); ap.add_argument("--stav", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--allow-truncated", action="store_true")
ap.add_argument("--snapshot", help="snapshot_<datum> z denni marze (Drive), blok next = kontrola souctu")
a = ap.parse_args()
cfg = load_cfg(a.config)
ar, ac, apot = agg(rows(a.alg)); mr, mc, mpot = agg(rows(a.myc))
dl, n = deals(a.pot)
dsum = sum(sum(d["m"]) for d in dl)
print(f"Algotech zavazana marze 2027: {(sum(ar)-sum(ac))/1e6:.1f} M, potencial (agregat) {sum(apot)/1e6:.1f} M, potencial (obchody) {dsum/1e6:.1f} M z {n} radku / {len(dl)} obchodu")
print(f"MyCom zavazana marze 2027: {(sum(mr)-sum(mc))/1e6:.1f} M, potencial {sum(mpot)/1e6:.1f} M")
if abs(dsum - sum(apot)) > 1000:
    print("POZOR: soucet obchodu se nerovna agregatu potencialu – chybi stranka dotazu na obchody?")
if a.snapshot:
    sn = load_cfg(a.snapshot).get("next", {})
    chk = [("Algotech zavazana", sum(ar)-sum(ac), sn.get("Algotech",{}).get("total",{}).get("marC")),
           ("Algotech potencial", sum(apot), sn.get("Algotech",{}).get("total",{}).get("marP")),
           ("MyCom zavazana", sum(mr)-sum(mc), sn.get("MyCom",{}).get("total",{}).get("marC")),
           ("MyCom potencial", sum(mpot), sn.get("MyCom",{}).get("total",{}).get("marP"))]
    for nm, mine, ref in chk:
        if ref is None: print(f"POZOR snapshot: chybi {nm} (blok next)"); continue
        d = mine - ref
        print(f"snapshot {nm}: CRM {mine/1e6:.2f} M vs denni marze {ref/1e6:.2f} M (rozdil {d/1e6:+.2f})")
        if abs(d) > 500000: print(f"POZOR snapshot: {nm} se lisi o vic nez 0,5 M – overit (pohyb v CRM od rana, nebo chyba dotazu)")
D = {"stav": a.stav, "alg": {"r": ar, "c": ac}, "myc": {"r": mr, "c": mc, "pot": mpot}, "deals": dl, "cfg": cfg}
tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html"), encoding="utf-8").read()
html = tpl.replace("__DATA__", json.dumps(D, ensure_ascii=False, separators=(",", ":"))).replace("__STAV__", a.stav)
open(a.out, "w", encoding="utf-8").write(html)
print(f"OK {a.out} ({len(html)//1024} kB)")
