# Aktualizace marze.algotech.info/vyhled2027 (model EBITDA 2027)

Postup pro naplánovaného agenta. Nic se neptej, chybu popiš ve shrnutí. Žádné e-maily.
Částky z CRM ani heslo nevypisuj do žádného veřejného místa (repo je veřejné, publikuje se jen šifrovaný soubor).

1. `git clone --depth 1 https://github.com/fzeman73-jpg/algotech-marze /home/user/am` (veřejné repo, čtení jde bez tokenu).
2. Google Drive, složka `1q4AnNfb_AtplTB99TsPSotCpB7k2w5Yk`:
   - Doc `vyhled2027_config` (id `1mCWAVVb3B4iEcyBhkI3rRgW5-97Y3NjADsBDh2hId7o`) → obsah `fileContent` zapiš beze změny do `/tmp/v/cfg.json` (markdown escapy `\_ \[ \]` build.py čistí sám). Náklady jsou RUČNÍ, nikdy je neměň.
   - Doc `publish_config` → heslo (`page_password`, pozor na escapy `\*` → `*`) ulož do `/tmp/v/pc.json` jako `{"page_password": "…"}`. Heslo nevypisuj.
3. SugarCRM `get_many_records`, modul `RC_RevenueCosts`, rok `2027-01-01`–`2027-12-31`.
   Filtr Algotech: `imr_invoicingmilestonesrows_rc_revenuecosts_1.d_departments_id_c` `not_one_of` `["7da725f6-7f1c-11ef-a224-005056bafed9","2082f79c-6170-11f0-b3e4-005056bafed9"]`; MyCom: `one_of` stejné.
   - **A (Algotech)** a **B (MyCom)**: fields `[{"field":"date_c","bucket":"month"},"im_invoicingmilestones_rc_revenuecosts_1.type_c","im_invoicingmilestones_rc_revenuecosts_1.stage_c"]`, metrics `[{"fn":"sum","field":"value_c"},{"fn":"count"}]`, filtr stage `not_one_of ["Closed Lost"]`, limit 200. Pole `rows` zapiš BEZE ZMĚNY do `/tmp/v/alg.json` a `/tmp/v/myc.json` a ověř `len()` = `row_count`.
   - **C (Algotech potenciál po obchodech)**: fields `["im_invoicingmilestones_rc_revenuecosts_1.name","assigned_user_link.full_name","im_invoicingmilestones_rc_revenuecosts_1.type_c",{"field":"date_c","bucket":"month"}]`, metrics `[{"fn":"sum","field":"value_c"}]`, filtr Algotech + stage `equals "Potential"`, order_by name asc + date_c_month asc, limit 200, stránkuj offset 0/200/400/… do `truncated:false`. Velké odpovědi se uloží do souboru automaticky (cesta je v odpovědi) – předej ty soubory přímo; malé zapiš ručně (`rows` beze změny).
4. `python3 /home/user/am/tools/vyhled2027/build.py --config /tmp/v/cfg.json --alg /tmp/v/alg.json --myc /tmp/v/myc.json --pot <soubory C…> --stav "<D. M. RRRR>" --out /tmp/v/out.html`
   - Kontrola: řádek `POZOR` = chyba (chybí stránka C nebo truncated) → oprav dotaz, jinak NEPUBLIKUJ.
   - Kontrola rozumnosti: zavázaná marže Algotech 2027 120–260 M, MyCom 5–40 M. Mimo pásmo → nepublikuj, nahlas.
5. `python3 /home/user/am/tools/encrypt_for_web.py /tmp/v/out.html /tmp/v/pc.json /tmp/v/enc.json; rm -f /tmp/v/pc.json`
6. Publikace: git push z cloudu nejde. Použij GitHub MCP konektor `push_files` (owner `fzeman73-jpg`, repo `algotech-marze`, branch `main`) s jediným souborem `docs/vyhled2027/dashboard.enc.json` = celý obsah `/tmp/v/enc.json` (vypiš `cat`, ~15 kB jeden řádek, vlož přesně).
7. Ověř: `curl -s https://raw.githubusercontent.com/fzeman73-jpg/algotech-marze/<sha commitu>/docs/vyhled2027/dashboard.enc.json | sha256sum` = `sha256sum /tmp/v/enc.json`. Když nesedí, pushni znovu (max 2×). Push na main sám spustí nasazení webu.
8. Shrnutí (2–4 věty, česky): zavázaná marže 2027 Algotech a MyCom, potenciál, EBITDA 2027 skupiny jen ze zavázaných (spočti z out.html dat nebo z výpisu build.py a configu) a změna proti minulému běhu, pokud ji znáš. Poslední věta: zda je publikováno.
