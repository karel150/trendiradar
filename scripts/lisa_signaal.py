#!/usr/bin/env python3
"""Loeb GitHubi vormi (issue form) sisu keskkonnamuutujast ISSUE_BODY ja lisab signaali faili config/signaalid.yaml."""
import os
import re
import sys
from pathlib import Path

import yaml

FAIL = Path(__file__).resolve().parent.parent / "config" / "signaalid.yaml"
SEKTORID = ["Sotsiaalne", "Tehnoloogiline", "Majanduslik", "Keskkond", "Poliitiline", "Väärtused"]
PREFIKS = {"Sotsiaalne": "s", "Tehnoloogiline": "t", "Majanduslik": "m", "Keskkond": "k", "Poliitiline": "p", "Väärtused": "v"}
TYYP = {"Trend": "trend", "Megatrend": "megatrend", "Nõrk signaal": "signaal", "Wild card": "wildcard"}
TASE = {"Madal": 1, "Keskmine": 2, "Kõrge": 3}
VALJAD = {
    "Signaali nimi": "nimi", "Sektor": "sektor", "Tüüp": "tyyp", "Horisont": "horisont", "Mõju": "moju",
    "Ebakindlus": "ebakindlus", "Kirjeldus": "kirjeldus", "Mõju Eesti majandusele": "moju_eestile", "MKM valdkond": "valdkond",
    "Teaduspäring (OpenAlex)": "openalex", "Meediapäring (GDELT)": "gdelt",
    "Wikipedia artikkel (ingliskeelse artikli pealkiri)": "wiki",
    "Hacker Newsi otsingusõna (ainult tehnoloogiateemadele)": "hn",
    "Märksõnad raportite sobitamiseks (komaga eraldatud, eesti ja inglise keeles)": "markesonad",
}


def parsi(keha):
    out = {}
    for blokk in re.split(r"^### ", keha or "", flags=re.M)[1:]:
        silt, _, vaartus = blokk.partition("\n")
        vaartus = vaartus.strip()
        if vaartus in ("_No response_", "None", ""):
            continue
        if silt.strip() in VALJAD:
            out[VALJAD[silt.strip()]] = vaartus
    return out


def valjund(nimi, vaartus):
    f = os.environ.get("GITHUB_OUTPUT")
    if f:
        with open(f, "a", encoding="utf-8") as h:
            h.write(f"{nimi}={vaartus.replace(chr(10), ' ')}\n")


def main():
    v = parsi(os.environ.get("ISSUE_BODY", ""))
    vead = [k for k in ("nimi", "sektor", "tyyp", "horisont", "moju", "ebakindlus") if k not in v]
    if vead:
        sys.exit("Puuduvad väljad: " + ", ".join(vead))
    if v["sektor"] not in SEKTORID:
        sys.exit(f"Tundmatu sektor: {v['sektor']}")
    horisont = {"0": 0, "2": 1, "5": 2, "1": 3}.get(v["horisont"][:1])
    if horisont is None:
        sys.exit(f"Tundmatu horisont: {v['horisont']}")

    olemas = yaml.safe_load(FAIL.read_text(encoding="utf-8")) or []
    if any(s.get("nimi", "").strip().lower() == v["nimi"].strip().lower() for s in olemas):
        sys.exit(f"Sama nimega signaal on juba olemas: {v['nimi']}")
    p = PREFIKS[v["sektor"]]
    numbrid = [int(m.group(1)) for s in olemas if (m := re.fullmatch(rf"{p}(\d+)", str(s.get("id", ""))))]
    uus_id = f"{p}{max(numbrid, default=0) + 1}"

    paringud = {k: v[k].strip() for k in ("openalex", "gdelt", "wiki", "hn") if v.get(k)}
    if paringud.get("wiki"):
        paringud["wiki"] = paringud["wiki"].replace(" ", "_")
    if v.get("markesonad"):
        paringud["markesonad"] = [x.strip() for x in v["markesonad"].split(",") if x.strip()]
    kirje = {
        "id": uus_id, "nimi": v["nimi"].strip(), "sektor": v["sektor"], "tyyp": TYYP.get(v["tyyp"], "trend"),
        "horisont": horisont, "moju": TASE.get(v["moju"], 2), "ebakindlus": TASE.get(v["ebakindlus"], 2),
        "kirjeldus": v.get("kirjeldus", "").strip(), "moju_eestile": v.get("moju_eestile", "").strip(),
        "valdkond": v.get("valdkond", "").strip(),
    }
    if paringud:
        kirje["paringud"] = paringud
    tekst = yaml.safe_dump([kirje], allow_unicode=True, sort_keys=False, width=200)
    with FAIL.open("a", encoding="utf-8") as h:
        h.write("\n" + tekst)
    print(f"Lisatud {uus_id}: {kirje['nimi']}")
    valjund("id", uus_id)
    valjund("nimi", kirje["nimi"])


if __name__ == "__main__":
    main()
