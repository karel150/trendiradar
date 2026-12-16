#!/usr/bin/env python3
"""MKM signaaliskanner: otsib uudiste- ja teadusvoogudest uusi nõrku signaale (horizon scanning).

Töövoog (JRC EU Policy Labi "AI-enhanced horizon scanning" eeskujul):
  1. kogumine     RSS-vood failist config/skanner.yaml
  2. hinne        Claude hindab iga uue uudise olulisust 1–10 koos põhjendusega
  3. kirjeldus    läve ületanud uudistele pealkiri, kokkuvõte, kirjeldus (5 osa) ja kategooriad
                  (STEEPV, tehnoloogiaradari grupid T01–T20, ELi kriitilised valdkonnad, TRL, seotud radarisignaalid)
  4. ülevaatus    iga signaal saab GitHub Issue'i (silt "skanner"); analüütik sulgeb selle:
                  "Close as completed" = kinnitatud, "Close as not planned" = tagasi lükatud
Tulemus: docs/data/skanner.json, mida näitab docs/skanner.html.

Kasutus:
  python scripts/skanner.py                 # täiskäivitus
  python scripts/skanner.py --ainult-sync   # ainult Issue'de staatuste sünkroonimine (API-võtit pole vaja)
  python scripts/skanner.py --max 5         # proovikäivitus väiksema mahuga
  python scripts/skanner.py --kuiv          # kogub ja näitab uudiseid, tehisaru ega Issue'sid ei kasuta

Keskkonnamuutujad: ANTHROPIC_API_KEY (hinne ja kirjeldus), GITHUB_TOKEN ja GITHUB_REPOSITORY (Issue'd).
"""
import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import time
from pathlib import Path

import feedparser
import requests
import yaml

JUUR = Path(__file__).resolve().parent.parent
CFG = JUUR / "config"
VALJUND = JUUR / "docs" / "data" / "skanner.json"
TANA = dt.date.today()
STEEPV_VAIKIMISI = ["Sotsiaalne", "Tehnoloogiline", "Majanduslik", "Keskkond", "Poliitiline", "Väärtused"]
TRL = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "teadmata"]
SILT = "skanner"
UA = "MKM-trendiradar-skanner/1.0 (+https://github.com/karel150/trendiradar)"
SESS = requests.Session()
SESS.headers["User-Agent"] = UA
# mudelid, millel on serveripoolne varumudel keeldumise korral (Haiku 5.5 seda ei toeta)
VARUMUDELIGA = ("claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-1", "claude-fable-5-2")


def logi(*a):
    print(*a, flush=True)


def loe_yaml(nimi):
    return yaml.safe_load((CFG / nimi).read_text(encoding="utf-8")) or {}


def uid(url):
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


def puhasta(t, n=None):
    t = re.sub(r"<[^>]+>", " ", t or "")
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    return t[:n] if n else t


# ---------------------------------------------------------------- 1. kogumine
def kogu_vood(vood, nahtud):
    uued, staatus = [], {}
    for v in vood:
        try:
            r = SESS.get(v["url"], timeout=30)
            r.raise_for_status()
            f = feedparser.parse(r.content)
            kirjed = []
            for e in f.entries:
                url = e.get("link")
                if not url or uid(url) in nahtud:
                    continue
                aeg = e.get("published_parsed") or e.get("updated_parsed")
                kirjed.append({"id": uid(url), "url": url, "pealkiri": puhasta(e.get("title")),
                               "kokkuvote": puhasta(e.get("summary"), 1500), "voog": v["nimi"],
                               "kuupaev": dt.date(*aeg[:3]).isoformat() if aeg else TANA.isoformat()})
            kirjed.sort(key=lambda k: k["kuupaev"], reverse=True)
            kirjed = kirjed[: int(v.get("max", 10))]
            uued += kirjed
            staatus[v["nimi"]] = {"ok": True, "uusi": len(kirjed)}
            logi(f"RSS {v['nimi']}: {len(kirjed)} uut")
        except Exception as e:  # noqa: BLE001
            staatus[v["nimi"]] = {"ok": False, "viga": str(e)[:200]}
            logi(f"! RSS {v['nimi']}: {e}")
    # sama uudis mitmes voos: jäta üks
    nah = set()
    uued = [k for k in uued if not (k["id"] in nah or nah.add(k["id"]))]
    return uued, staatus


def taistekst(url, varu):
    """Artikli täistekst; kui lehte ei saa, siis RSS-i kokkuvõte."""
    try:
        import trafilatura
        leht = trafilatura.fetch_url(url)
        tekst = trafilatura.extract(leht, include_comments=False, include_tables=False) if leht else None
        if tekst and len(tekst) > len(varu):
            return tekst[:20000], len(tekst) > 20000
    except Exception as e:  # noqa: BLE001
        logi(f"  täisteksti ei saanud ({type(e).__name__}), kasutan kokkuvõtet")
    return varu, False


# ---------------------------------------------------------------- 2.–3. Claude
class Claude:
    def __init__(self, cfg):
        import anthropic
        self.anthropic = anthropic
        self.client = anthropic.Anthropic()
        self.cfg = cfg
        self.kasutus = {"sisend": 0, "valjund": 0, "vahemalust": 0, "paringuid": 0}

    def json_paring(self, mudel, effort, susteem, sisend, skeem, max_tokens):
        """Struktureeritud JSON-vastus. Tagastab dict või None (keeldumine / katkenud vastus)."""
        param = dict(
            model=mudel, max_tokens=max_tokens,
            system=[{"type": "text", "text": susteem, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": sisend}],
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": skeem}},
        )
        if mudel in VARUMUDELIGA:
            vastus = self.client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **param)
        else:
            vastus = self.client.messages.create(**param)
        u = vastus.usage
        self.kasutus["paringuid"] += 1
        self.kasutus["sisend"] += u.input_tokens or 0
        self.kasutus["valjund"] += u.output_tokens or 0
        self.kasutus["vahemalust"] += getattr(u, "cache_read_input_tokens", 0) or 0
        if vastus.stop_reason in ("refusal", "max_tokens"):
            logi(f"  ! vastus katkes ({vastus.stop_reason})")
            return None
        tekst = next((b.text for b in vastus.content if b.type == "text"), None)
        return json.loads(tekst) if tekst else None


def hinde_susteem(cfg):
    k = cfg.get("hinde_kriteeriumid") or {}
    return (
        "Sa oled kogenud tulevikuseire (horizon scanning) analüütik Eesti Majandus- ja Kommunikatsiooniministeeriumis. "
        "Hinda, kas uudis on tehnoloogia- või innovatsioonisignaal, mida tasub teadus-, arendus- ja innovatsioonipoliitikas jälgida.\n\n"
        "Pea oluliseks, kui uudis näitab:\n- " + "\n- ".join(k.get("oluline", [])) + "\n\n"
        "Ära pea oluliseks:\n- " + "\n- ".join(k.get("ebaoluline", [])) + "\n\n"
        "Hinne 1–10: 1–3 ebaoluline, 4–6 huvitav aga mitte signaal, 7–8 selge signaal, 9–10 potentsiaalselt murranguline. "
        "Ole konservatiivne: hinda ainult esitatud teksti põhjal, ära oleta. Põhjendus 1–2 lauset eesti keeles."
    )


HINDE_SKEEM = {
    "type": "object",
    "properties": {
        "hinne": {"type": "integer"},
        "liik": {"type": "string", "enum": ["tehnoloogia", "kontekstitegur", "ei kumbki"]},
        "pohjendus": {"type": "string"},
    },
    "required": ["hinne", "liik", "pohjendus"],
    "additionalProperties": False,
}


def kirjelduse_susteem(steepv, tehn, radar, kriit):
    return (
        "Sa oled strateegiline tehnoloogiaanalüütik, kes kirjeldab tekkivaid tehnoloogiasignaale Eesti "
        "teadus-, arendus- ja innovatsioonipoliitika jaoks. Toon on objektiivne, lühike ja tõenduspõhine; "
        "väldi hõiset ja liialdusi. Kirjuta selges eesti keeles, ingliskeelsed erialaterminid sulgudes. Selgita lühendid.\n\n"
        "Reeglid:\n- kasuta ainult esitatud allikateksti; kui midagi pole tekstis, ära seda lisa\n"
        "- kategooriad vali ainult etteantud loenditest; vali ainult otseselt seotud kategooriad, mitte kaudsed\n"
        "- iga kategooria valikul pea silmas konkreetset kohta tekstis (põhjendus peab sellele viitama)\n"
        "- kui sobivat kategooriat pole, jäta loend tühjaks\n\n"
        "Väljund:\n- pealkiri (tehnoloogia ja selle uudsus) ja alapealkiri\n- kokkuvõte umbes 50 sõna\n"
        "- kirjeldus kokku umbes 300 sõna viies osas: ülevaade, uudsus, rakendused, võimalused (sh Eestile), väljakutsed ja edasine areng\n"
        "- TRL (tehnoloogia valmidustase 1–9) või 'teadmata'\n"
        "- uudsus ja mõju skaalal 1–5 (1 = väga madal, 3 = mõõdukas, 5 = murranguline)\n\n"
        "STEEPV-sektorid:\n- " + "\n- ".join(steepv) + "\n\n"
        "Tehnoloogiaradari grupid:\n" + "\n".join(f"- {t['id']}: {t['nimi']} – {t.get('kirjeldus', '')}" for t in tehn) + "\n\n"
        "ELi kriitilised tehnoloogiavaldkonnad:\n- " + "\n- ".join(kriit) + "\n\n"
        "Tulevikuseire radari olemasolevad signaalid (seo ainult siis, kui uudis neid otseselt puudutab):\n"
        + "\n".join(f"- {s['id']}: {s['nimi']}" for s in radar)
    )


def kirjelduse_skeem(steepv, tehn, radar, kriit):
    loend = lambda vaartused: {"type": "array", "items": {"type": "string", "enum": vaartused}}
    tekst = {"type": "string"}
    return {
        "type": "object",
        "properties": {
            "pealkiri": tekst, "alapealkiri": tekst, "kokkuvote": tekst,
            "kirjeldus": {
                "type": "object",
                "properties": {k: tekst for k in ("ylevaade", "uudsus", "rakendused", "voimalused", "valjakutsed")},
                "required": ["ylevaade", "uudsus", "rakendused", "voimalused", "valjakutsed"],
                "additionalProperties": False,
            },
            "steepv": {"type": "string", "enum": steepv},
            "tehnoloogiad": loend([t["id"] for t in tehn]),
            "kriitilised_valdkonnad": loend(kriit),
            "seotud_signaalid": loend([s["id"] for s in radar]),
            "trl": {"type": "string", "enum": TRL},
            "uudsus": {"type": "integer"},
            "moju": {"type": "integer"},
            "kategooriate_pohjendus": tekst,
        },
        "required": ["pealkiri", "alapealkiri", "kokkuvote", "kirjeldus", "steepv", "tehnoloogiad",
                     "kriitilised_valdkonnad", "seotud_signaalid", "trl", "uudsus", "moju", "kategooriate_pohjendus"],
        "additionalProperties": False,
    }


def kitsenda(x, lo, hi):
    try:
        return max(lo, min(hi, int(x)))
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- 4. GitHub Issue'd
class GitHub:
    def __init__(self):
        self.token = os.environ.get("GITHUB_TOKEN", "").strip()
        self.repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
        self.ok = bool(self.token and self.repo)
        self.api = f"https://api.github.com/repos/{self.repo}"
        self.h = {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
                  "X-GitHub-Api-Version": "2022-11-28", "User-Agent": UA}

    def loo(self, pealkiri, keha):
        r = SESS.post(f"{self.api}/issues", headers=self.h, json={"title": pealkiri[:250], "body": keha, "labels": [SILT]}, timeout=30)
        r.raise_for_status()
        return r.json()["number"]

    def suletud(self):
        """{issue number: "kinnitatud" | "tagasi"} kõigi suletud skanneri Issue'de kohta."""
        out, leht = {}, 1
        while True:
            r = SESS.get(f"{self.api}/issues", headers=self.h, timeout=30,
                         params={"labels": SILT, "state": "closed", "per_page": 100, "page": leht})
            r.raise_for_status()
            d = r.json()
            for i in d:
                if "pull_request" in i:
                    continue
                out[i["number"]] = "kinnitatud" if i.get("state_reason") == "completed" else "tagasi"
            if len(d) < 100:
                return out
            leht += 1


def issue_keha(s, vaate_url):
    k = s["kirjeldus"]
    rida = lambda nimi, v: f"| {nimi} | {v} |"
    return "\n".join([
        f"**{s['alapealkiri']}**", "", s["kokkuvote"], "",
        f"Allikas: [{s['allika_pealkiri']}]({s['url']}) · {s['voog']} · {s['kuupaev']}", "",
        "### Ülevaade", k["ylevaade"], "", "### Uudsus", k["uudsus"], "", "### Rakendused", k["rakendused"], "",
        "### Võimalused", k["voimalused"], "", "### Väljakutsed ja edasine areng", k["valjakutsed"], "",
        "### Tehisaru hinnang", "| | |", "|---|---|",
        rida("Olulisus", f"{s['hinne']}/10 – {s['hinde_pohjendus']}"),
        rida("Uudsus / mõju", f"{s['uudsus']}/5 · {s['moju']}/5"),
        rida("TRL", s["trl"]),
        rida("STEEPV", s["steepv"]),
        rida("Tehnoloogiaradar", ", ".join(s["tehnoloogiad"]) or "–"),
        rida("ELi kriitilised valdkonnad", ", ".join(s["kriitilised_valdkonnad"]) or "–"),
        rida("Seotud radarisignaalid", ", ".join(s["seotud_signaalid"]) or "–"), "",
        f"Kategooriate põhjendus: {s['kategooriate_pohjendus']}", "",
        "---",
        "**Analüütikule:** kinnita signaal nupuga **Close issue → Close as completed**; lükka tagasi nupuga "
        "**Close as not planned**. Kinnitatud signaalid ilmuvad vaatesse " + vaate_url + " mõne minuti jooksul.",
        f"<!-- skanner-id: {s['id']} -->",
    ])


# ---------------------------------------------------------------- põhitöö
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ainult-sync", action="store_true", help="ainult Issue'de staatuste sünkroonimine")
    ap.add_argument("--kuiv", action="store_true", help="ainult kogumine, tehisaru ega Issue'sid ei kasutata")
    ap.add_argument("--max", type=int, help="kõige rohkem hinnatavaid uudiseid (vaikimisi config/skanner.yaml)")
    a = ap.parse_args()

    cfg = loe_yaml("skanner.yaml")
    tehn_cfg = loe_yaml("tehnoloogiad.yaml")
    sig_cfg = loe_yaml("signaalid.yaml")
    tehn = [{"id": t["id"], "nimi": t["nimi"], "kirjeldus": t.get("kirjeldus", "")} for t in tehn_cfg.get("signaalid", [])]
    radar = [{"id": s["id"], "nimi": s["nimi"]} for s in (sig_cfg.get("signaalid") if isinstance(sig_cfg, dict) else sig_cfg) or []]
    steepv = (sig_cfg.get("sektorid") if isinstance(sig_cfg, dict) else None) or STEEPV_VAIKIMISI
    kriit = list(cfg.get("kriitilised_valdkonnad") or [])

    andmed = json.loads(VALJUND.read_text(encoding="utf-8")) if VALJUND.exists() else {}
    signaalid = andmed.get("signaalid", [])
    nahtud = andmed.get("nahtud", {})
    gh = GitHub()

    # analüütiku otsused Issue'dest
    if gh.ok:
        try:
            otsused = gh.suletud()
            muudetud = 0
            for s in signaalid:
                uus = otsused.get(s.get("issue"))
                if uus and s.get("staatus") != uus:
                    s["staatus"], s["otsustatud"] = uus, TANA.isoformat()
                    muudetud += 1
            logi(f"Issue'dest uuendatud staatusi: {muudetud}")
        except Exception as e:  # noqa: BLE001
            logi(f"! Issue'de sünkroonimine ebaõnnestus: {e}")
    else:
        logi("GITHUB_TOKEN/GITHUB_REPOSITORY puudub – Issue'sid ei kasutata")

    kokku = {"hinnatud": 0, "signaale": 0, "vigu": 0}
    vood_staatus = andmed.get("vood_staatus", {})
    kasutus = None
    if not a.ainult_sync:
        uued, vood_staatus = kogu_vood(cfg.get("vood") or [], nahtud)
        uued = uued[: a.max or int(cfg.get("max_hinnata", 80))]
        logi(f"Hindamiseks {len(uued)} uut uudist")
        if a.kuiv:
            for k in uued:
                logi(f"  [{k['voog']}] {k['pealkiri']}")
            return
        if not os.environ.get("ANTHROPIC_API_KEY"):
            sys.exit("ANTHROPIC_API_KEY puudub: lisa see repo saladustesse (Settings → Secrets and variables → Actions).")

        claude = Claude(cfg)
        h_sys, k_sys = hinde_susteem(cfg), kirjelduse_susteem(steepv, tehn, radar, kriit)
        k_skeem = kirjelduse_skeem(steepv, tehn, radar, kriit)
        lavi, max_sig = int(cfg.get("lavi", 7)), int(cfg.get("max_signaale", 15))
        vaate_url = "https://karel150.github.io/trendiradar/skanner.html"

        for k in uued:
            try:
                h = claude.json_paring(cfg.get("mudel_hinne", "claude-opus-5-5"), cfg.get("effort_hinne", "low"), h_sys,
                                       f"Allikas: {k['voog']}\nPealkiri: {k['pealkiri']}\n\n{k['kokkuvote']}", HINDE_SKEEM, 4000)
            except Exception as e:  # noqa: BLE001
                kokku["vigu"] += 1
                logi(f"! hinne {k['id']}: {type(e).__name__}: {str(e)[:200]}")
                if kokku["vigu"] >= 5:
                    logi("!! liiga palju järjestikuseid vigu, lõpetan")
                    break
                continue
            nahtud[k["id"]] = TANA.isoformat()
            kokku["hinnatud"] += 1
            kokku["vigu"] = 0
            if not h:
                continue
            hinne = kitsenda(h.get("hinne"), 1, 10) or 0
            logi(f"  {hinne:2d}/10 {k['pealkiri'][:90]}")
            if hinne < lavi or h.get("liik") == "ei kumbki" or kokku["signaale"] >= max_sig:
                continue
            try:
                tekst, lyhendatud = taistekst(k["url"], k["kokkuvote"])
                sisend = (f"Allikas: {k['voog']} ({k['url']})\nKuupäev: {k['kuupaev']}\nPealkiri: {k['pealkiri']}\n\n"
                          + ("[Tekst on pikkuse tõttu lühendatud]\n\n" if lyhendatud else "") + tekst)
                d = claude.json_paring(cfg.get("mudel_kirjeldus", "claude-opus-5-5"), cfg.get("effort_kirjeldus", "medium"),
                                       k_sys, sisend, k_skeem, 12000)
                if not d:
                    continue
                s = {
                    "id": k["id"], "url": k["url"], "allika_pealkiri": k["pealkiri"], "voog": k["voog"], "kuupaev": k["kuupaev"],
                    "leitud": TANA.isoformat(), "staatus": "ootel", "issue": None,
                    "hinne": hinne, "liik": h.get("liik"), "hinde_pohjendus": h.get("pohjendus", ""),
                    **{x: d[x] for x in ("pealkiri", "alapealkiri", "kokkuvote", "kirjeldus", "steepv", "tehnoloogiad",
                                         "kriitilised_valdkonnad", "seotud_signaalid", "trl", "kategooriate_pohjendus")},
                    "uudsus": kitsenda(d.get("uudsus"), 1, 5), "moju": kitsenda(d.get("moju"), 1, 5),
                }
                if gh.ok:
                    s["issue"] = gh.loo(f"[Signaal] {s['pealkiri']}", issue_keha(s, vaate_url))
                signaalid.append(s)
                kokku["signaale"] += 1
                kokku["vigu"] = 0
                logi(f"  -> signaal: {s['pealkiri']}" + (f" (Issue #{s['issue']})" if s["issue"] else ""))
            except Exception as e:  # noqa: BLE001
                kokku["vigu"] += 1
                logi(f"! kirjeldus {k['id']}: {type(e).__name__}: {str(e)[:200]}")
                nahtud.pop(k["id"], None)  # proovi järgmisel korral uuesti
        kasutus = claude.kasutus
        logi(f"Claude: {kasutus}")

    piir = (TANA - dt.timedelta(days=int(cfg.get("nahtud_paevi", 120)))).isoformat()
    nahtud = {k: v for k, v in nahtud.items() if v >= piir}
    signaalid.sort(key=lambda s: (s.get("leitud", ""), s.get("hinne", 0)), reverse=True)
    VALJUND.parent.mkdir(parents=True, exist_ok=True)
    VALJUND.write_text(json.dumps({
        "uuendatud": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "lavi": int(cfg.get("lavi", 7)),
        "taksonoomiad": {"steepv": steepv, "tehnoloogiad": tehn, "kriitilised_valdkonnad": kriit, "radarisignaalid": radar},
        "viimane_kaivitus": {**kokku, "kasutus": kasutus} if not a.ainult_sync else andmed.get("viimane_kaivitus"),
        "vood_staatus": vood_staatus,
        "signaalid": signaalid,
        "nahtud": nahtud,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    logi(f"Kirjutatud {VALJUND} ({len(signaalid)} signaali, neist kinnitatud "
         f"{sum(1 for s in signaalid if s.get('staatus') == 'kinnitatud')})")


if __name__ == "__main__":
    main()
