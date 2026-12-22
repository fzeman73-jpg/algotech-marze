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

MYCOM = {"7da725f6-7f1c-11ef-a224-005056bafed9", "2082f79c-6170-11f0-b3e4-005056bafed9"}
EXPINIT = {"cee39878-b346-11f0-b609-005056bafed9"}
DEPT = {"1d32069c-ce4a-11e9-9138-005056ba941b": "Service Desk", "2082f79c-6170-11f0-b3e4-005056bafed9": "MyCom – dotace",
        "26c34b8a-ce4a-11e9-bec4-005056ba941b": "Vývoj SW na zakázku", "2ce981b8-2cb0-11ef-92d1-005056bafed9": "AI",
        "52ae55f2-d55f-11e9-a60b-005056ba941b": "Management", "60961c72-d55f-11e9-b812-005056ba941b": "Sales",
        "618fac26-8698-11e9-be52-005056ba941b": "CRM", "69f3df86-8698-11e9-90af-005056ba941b": "Cloud",
        "6b20a464-d55f-11e9-be5c-005056ba941b": "Konzultace", "6c820d1c-7b3e-11eb-b5ea-005056ba941b": "ERP",
        "6ea834fa-8698-11e9-bd3d-005056ba941b": "Business komunikace", "78395308-d55f-11e9-a02b-005056ba941b": "Rozvoj Algotech",
        "7da725f6-7f1c-11ef-a224-005056bafed9": "MyCom", "96e8d530-d55f-11e9-a532-005056ba941b": "Režie",
        "c8ccdcc0-3dc6-11ea-bb48-005056ba941b": "Algo CC", "cee39878-b346-11f0-b609-005056bafed9": "EXPINIT"}

def ent_of(d):
    return "myc" if d in MYCOM else ("exp" if d in EXPINIT else "alg")

def zak_rows(files):
    seen = {}
    for f in files:
        for r in rows(f):
            a = r.get("im_invoicingmilestones_rc_revenuecosts_1_account_id_c") or ""
            d = r.get("imr_invoicingmilestonesrows_rc_revenuecosts_1_d_departments_id_c") or ""
            seen[(a, d, k(r, "type_c"), int(r.get("im_invoicingmilestones_rc_revenuecosts_1_recurring_invoicing_c") or 0))] = float(r["sum_value_c"])
    cell = {}
    for (a, d, t, rc), v in seen.items():
        c = cell.setdefault((a, d), [0.0, 0.0, 0.0])  # vynos opakovany, vynos projektovy, naklad
        if t in ("revenue", "Výnosový"): c[0 if rc else 1] += v
        else: c[2] += v
    return cell, len(seen)

def zak_summary(cell, names):
    E = {e: {"rr": 0.0, "rp": 0.0, "c": 0.0, "mr": 0.0} for e in ("alg", "myc", "exp")}
    acc, dep = {}, {}
    for (a, d), (rr, rp, c) in cell.items():
        e = ent_of(d); m = rr + rp - c; mr = m * rr / (rr + rp) if rr + rp > 0 else 0.0
        x = E[e]; x["rr"] += rr; x["rp"] += rp; x["c"] += c; x["mr"] += mr
        y = dep.setdefault(d, {"n": DEPT.get(d, "Neznámé středisko"), "e": e, "m": 0.0, "mr": 0.0, "r": 0.0}); y["m"] += m; y["mr"] += mr; y["r"] += rr + rp
        if e != "exp":
            z = acc.setdefault(a, {"m": 0.0, "mr": 0.0, "e": set()}); z["m"] += m; z["mr"] += mr; z["e"].add(e)
    tot = sum(z["m"] for z in acc.values())
    top = sorted(acc.items(), key=lambda x: -x[1]["m"])
    out = {"ent": {e: {kk: round(v) for kk, v in x.items()} for e, x in E.items()},
           "dep": sorted([{**y, "m": round(y["m"]), "mr": round(y["mr"]), "r": round(y["r"])} for y in dep.values()], key=lambda y: -y["m"]),
           "top": [{"n": names.get(a, "(bez zákazníka)" if not a else "zákazník " + a[:8]), "m": round(z["m"]), "mr": round(z["mr"]),
                    "e": "+".join(sorted(z["e"]))} for a, z in top[:15]],
           "nacc": len(acc), "mtot": round(tot),
           "shares": {str(n): round(sum(z["m"] for _, z in top[:n]) / tot, 4) if tot else 0 for n in (1, 5, 10, 20)}}
    return out, [a for a, _ in top]

ap = argparse.ArgumentParser()
ap.add_argument("--config"); ap.add_argument("--alg"); ap.add_argument("--myc")
ap.add_argument("--pot", nargs="+"); ap.add_argument("--stav"); ap.add_argument("--out")
ap.add_argument("--allow-truncated", action="store_true")
ap.add_argument("--exp", help="Expinit (stredisko EXPINIT), stejne pole jako --alg")
ap.add_argument("--zak", nargs="+", help="dotaz D: zavazane 2027 po zakaznik x stredisko x typ x opakovane (vsechny stranky)")
ap.add_argument("--accounts", help="nazvy zakazniku: rows z Accounts (id, name)")
ap.add_argument("--top-ids", type=int, help="jen vypis id top N zakazniku podle marze (pro dotaz na nazvy) a konec")
ap.add_argument("--prev", help="rada snapshotu z Power BI (Doc vyhled2027_rok_predtim): marze roku pred tim ke stejnemu dni")
ap.add_argument("--potdep", help="dotaz G: potencial 2027 po stredisko x typ (sum value_c) = potencial dnes v tabulce po strediscich")
ap.add_argument("--rada", help="Doc vyhled2027_strediska_rada: denni rada po strediscich z Power BI (rok plneni o rok drive)")
ap.add_argument("--snapshot", help="snapshot_<datum> z denni marze (Drive), blok next = kontrola souctu")
a = ap.parse_args()
if a.top_ids:
    cell, _ = zak_rows(a.zak)
    _, ids = zak_summary(cell, {})
    print(json.dumps([i for i in ids if i][:a.top_ids])); sys.exit(0)
cfg = load_cfg(a.config)
ar, ac, apot = agg(rows(a.alg)); mr, mc, mpot = agg(rows(a.myc))
dl, n = deals(a.pot)
dsum = sum(sum(d["m"]) for d in dl)
print(f"Algotech zavazana marze 2027: {(sum(ar)-sum(ac))/1e6:.1f} M, potencial (agregat) {sum(apot)/1e6:.1f} M, potencial (obchody) {dsum/1e6:.1f} M z {n} radku / {len(dl)} obchodu")
print(f"MyCom zavazana marze 2027: {(sum(mr)-sum(mc))/1e6:.1f} M, potencial {sum(mpot)/1e6:.1f} M")
if abs(dsum - sum(apot)) > 1000:
    print("POZOR: soucet obchodu se nerovna agregatu potencialu – chybi stranka dotazu na obchody?")
if a.exp:
    er, ec, epot = agg(rows(a.exp))
    print(f"Expinit CRM 2027: vynosy zavazane {sum(er)/1e6:.1f} M, naklady {sum(ec)/1e6:.1f} M, potencial {sum(epot)/1e6:.1f} M (EBITDA Expinitu zustava rucni)")
else:
    er, ec, epot = [0]*12, [0]*12, [0]*12
if a.snapshot:
    sn = load_cfg(a.snapshot).get("next", {})
    ex_z = (sum(er) - sum(ec)) if a.exp else 0
    chk = [("Algotech zavazana", sum(ar)-sum(ac), sn.get("Algotech",{}).get("total",{}).get("marC")),
           ("Algotech potencial", sum(apot), sn.get("Algotech",{}).get("total",{}).get("marP")),
           ("MyCom zavazana", sum(mr)-sum(mc), sn.get("MyCom",{}).get("total",{}).get("marC")),
           ("MyCom potencial", sum(mpot), sn.get("MyCom",{}).get("total",{}).get("marP"))]
    for nm, mine, ref in chk:
        if ref is None: print(f"POZOR snapshot: chybi {nm} (blok next)"); continue
        d = mine - ref
        if nm == "Algotech zavazana" and abs(d) > 500000 and abs(d + ex_z) <= 500000:
            print(f"snapshot {nm}: denni marze zapocitava Expinit do Algotechu ({ex_z/1e6:.2f} M), po odecteni sedi"); continue
        print(f"snapshot {nm}: CRM {mine/1e6:.2f} M vs denni marze {ref/1e6:.2f} M (rozdil {d/1e6:+.2f})")
        if abs(d) > 500000: print(f"POZOR snapshot: {nm} se lisi o vic nez 0,5 M – overit (pohyb v CRM od rana, nebo chyba dotazu)")
Z = None
if a.zak:
    cell, nz = zak_rows(a.zak)
    names = {}
    if a.accounts:
        for r in rows(a.accounts): names[r["id"]] = r["name"]
    Z, _ = zak_summary(cell, names)
    ze = Z["ent"]
    for e, lbl, mine in (("alg", "Algotech", sum(ar) - sum(ac)), ("myc", "MyCom", sum(mr) - sum(mc)), ("exp", "Expinit", sum(er) - sum(ec))):
        zm = ze[e]["rr"] + ze[e]["rp"] - ze[e]["c"]
        print(f"zakaznici {lbl}: marze {zm/1e6:.2f} M (z toho opakovana {ze[e]['mr']/1e6:.2f}) vs mesicni dotaz {mine/1e6:.2f} M")
        if abs(zm - mine) > 100000: print(f"POZOR zakaznici: {lbl} nesedi na mesicni dotaz (chybi stranka dotazu D?)")
    print(f"koncentrace: top10 = {Z['shares']['10']*100:.1f} % marze Algotech+MyCom, {Z['nacc']} zakazniku, {nz} radku D")
PREV = None
if a.prev:
    import re as _re, datetime as _dt
    raw = open(a.prev, encoding="utf-8").read()
    raw = _re.sub(r'\\([\[\]\-_*&<>!#~])', r'\1', raw)
    pv = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    m = _re.match(r"\s*(\d+)\.\s*(\d+)\.\s*(\d{4})", a.stav or "")
    if m:
        dnes = _dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        try: cil = dnes.replace(year=dnes.year - 1)
        except ValueError: cil = dnes.replace(year=dnes.year - 1, day=28)
        best = min(pv["s"], key=lambda k: (abs((_dt.date.fromisoformat(k) - cil).days), k > cil.isoformat()))
        v = pv["s"][best]; bd = _dt.date.fromisoformat(best)
        PREV = {"d": f"{bd.day}. {bd.month}. {bd.year}", "presne": bd == cil, "rok": 2026,
                "alg": {"z": v[0] * 1e6, "p": v[1] * 1e6}, "myc": {"z": v[2] * 1e6, "p": v[3] * 1e6}}
        print(f"rok pred tim: snapshot {best} (cil {cil}{', presne' if bd == cil else ', nejblizsi'}): Alg {v[0]:.1f}/{v[1]:.1f}, MyCom {v[2]:.1f}/{v[3]:.1f} M")
    else: print("POZOR prev: --stav nejde precist jako datum, srovnani vynechano")
PDEP = None
if a.potdep:
    PDEP = {}
    for r in rows(a.potdep):
        d = r.get("imr_invoicingmilestonesrows_rc_revenuecosts_1_d_departments_id_c") or ""
        v = float(r["sum_value_c"]); n_ = DEPT.get(d, "Neznámé středisko")
        PDEP[n_] = PDEP.get(n_, 0.0) + (v if k(r, "type_c") in ("revenue", "Výnosový") else -v)
    PDEP = {x: round(v) for x, v in PDEP.items()}
    print("potencial po strediscich: " + ", ".join(f"{x} {v/1e6:.1f}" for x, v in sorted(PDEP.items(), key=lambda t: -t[1])))
if a.rada:
    import re as _re, datetime as _dt
    raw = open(a.rada, encoding="utf-8").read()
    raw = _re.sub(r'\\([\[\]\-_*&<>!#~])', r'\1', raw)
    rd = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    m = _re.match(r"\s*(\d+)\.\s*(\d+)\.\s*(\d{4})", a.stav or "")
    if m:
        dnes = _dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        try: cil = dnes.replace(year=dnes.year - 1)
        except ValueError: cil = dnes.replace(year=dnes.year - 1, day=28)
        d0 = _dt.date.fromisoformat(rd["d0"]); ci = (cil - d0).days
        den = min(rd["dny"], key=lambda i: (abs(i - ci), i > ci)); bd = d0 + _dt.timedelta(days=den)
        sl = cfg.setdefault("strediska_loni", {"rok0": 2026, "zdroj": "Power BI, Výhledy - snapshot", "dep": {}})
        sl["d0"] = f"{bd.day}. {bd.month}. {bd.year}"; sl["d1"] = a.stav
        for nm, ser in rd["dep"].items():
            z = p = 0
            for i, zz, pp in ser:
                if i > den: break
                z, p = zz, pp
            x = sl["dep"].setdefault(nm, {"z1": 0, "p1": 0}); x["z0"] = z / 10; x["p0"] = p / 10
        print(f"strediska loni: snapshot {bd} (cil {cil}{', presne' if bd == cil else ', nejblizsi'}), {len(rd['dep'])} stredisek")
        if abs((bd - cil).days) > 7: print("POZOR rada: nejblizsi snapshot je vic nez 7 dni od data o rok drive – doplnit radu z Power BI")
    else: print("POZOR rada: --stav nejde precist jako datum, tabulka po strediscich zustava ze statickeho snapshotu")
D = {"stav": a.stav, "prev": PREV, "alg": {"r": ar, "c": ac}, "myc": {"r": mr, "c": mc, "pot": mpot}, "exp": {"r": er, "c": ec, "pot": epot},
     "deals": dl, "zak": Z, "cfg": cfg}
tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html"), encoding="utf-8").read()
SLC = cfg.get("strediska_loni")
if SLC and PDEP is not None:  # potencial dnes zive z CRM (dotaz G)
    for nm, x in SLC.get("dep", {}).items(): x["p1"] = round(PDEP.get(nm, 0) / 1e6, 2)
    SLC["d1"] = a.stav
    tpl = tpl.replace("potenciál dnes = snapshot k ${SL.d1} (${SL.zdroj}); zavázaná dnes se počítá živě z CRM.",
                      "zdroj ${SL.zdroj}, stejný den o rok dřív (když snapshot chybí, nejbližší). Zavázaná i potenciál dnes se každé ráno počítají živě z CRM.")
    tpl = tpl.replace('<th>Potenciál dnes<small class="py">k ${esc(SL.d1)}', '<th>Potenciál dnes<small class="py">dnes')
html = tpl.replace("__DATA__", json.dumps(D, ensure_ascii=False, separators=(",", ":"))).replace("__STAV__", a.stav)
open(a.out, "w", encoding="utf-8").write(html)
print(f"OK {a.out} ({len(html)//1024} kB)")
