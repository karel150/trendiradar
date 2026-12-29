#!/usr/bin/env python3
"""MKM trendiradar: kogub signaalide andmed päris allikatest ja kirjutab docs/data/radar.json.

Allikad (kiht -> allikas):
  teadus     OpenAlex (teadustööde arv aastas, viimase aasta enimviidatud tööd)
  patendid   EPO OPS (avaldatud patendidokumentide arv aastas, värsked patendid)
  meedia     GDELT 2.0 DOC API (meedia tähelepanu osakaal 3 kuu jooksul, värsked artiklid)
  tähelepanu Wikipedia vaatamised (24 kuud)
  tehnoloogia Hacker News (lugude arv kvartalite kaupa)
  poliitika  mõttekodade ja asutuste RSS-vood, sobitatud märksõnadega
  majandus   Eurostat (Eesti kontrollnäitajad)

Kasutus:
  python scripts/kogu.py                    # kõik signaalid ja allikad
  python scripts/kogu.py --ainult t1,m3     # ainult osa signaale (testimiseks)
  python scripts/kogu.py --allikad wiki,hn  # ainult osa allikaid
  python scripts/kogu.py --naidis           # sünteetilised näidisandmed ilma võrguta (arenduseks)
  python scripts/kogu.py --radar tehnoloogiad   # teine radar (config/tehnoloogiad.yaml -> docs/data/tehnoloogiad.json)

Keskkonnamuutujad (valikulised): KONTAKT_EPOST (OpenAlexi "polite pool"), OPENALEX_API_KEY, EPO_KEY ja EPO_SECRET (patendid).
"""
import argparse
import datetime as dt
import html
import json
import math
import os
import random
import re
import statistics as stx
import sys
import time
from pathlib import Path
from urllib.parse import quote

import feedparser
import requests
import yaml

JUUR = Path(__file__).resolve().parent.parent
CFG = JUUR / "config"
VALJUND = JUUR / "docs" / "data"
AJALUGU = VALJUND / "ajalugu"

SEKTORID = ["Sotsiaalne", "Tehnoloogiline", "Majanduslik", "Keskkond", "Poliitiline", "Väärtused"]
HORISONDID = [["0–2 a", "Tegutse"], ["2–5 a", "Valmistu"], ["5–10 a", "Jälgi"], ["10+ a", "Skanni"]]
TYYBID = {"megatrend", "trend", "signaal", "wildcard"}
TUNTUD_VALJAD = {"id", "nimi", "sektor", "tyyp", "horisont", "moju", "ebakindlus", "kirjeldus", "moju_eestile", "valdkond",
                 "paringud", "eurostat", "hs"}
HOO_ALLIKAD = ["openalex", "epo", "cordis", "wiki", "gdelt", "hn"]   # tähelepanu ja teadmus
TURU_ALLIKAD = ["comext", "ted", "sec"]                                # turg ja kasutuselevõtt
KOIK_ALLIKAD = HOO_ALLIKAD + TURU_ALLIKAD + ["eurostat", "rss"]

KONTAKT = os.environ.get("KONTAKT_EPOST", "").strip()
OA_KEY = os.environ.get("OPENALEX_API_KEY", "").strip()
EPO_KEY = os.environ.get("EPO_KEY", "").strip()
EPO_SECRET = os.environ.get("EPO_SECRET", "").strip()
UA = "MKM-trendiradar/1.0 (+https://github.com/karel150/trendiradar" + (f"; {KONTAKT}" if KONTAKT else "") + ")"
SESS = requests.Session()
SESS.headers["User-Agent"] = UA
TANA = dt.date.today()


def logi(*a):
    print(*a, flush=True)


def hangi(url, params=None, tries=3, oota=2.0, kas_json=True, timeout=45):
    viga = None
    for k in range(tries):
        try:
            r = SESS.get(url, params=params, timeout=timeout)
            if r.status_code == 429:
                # server ütleb sageli ise, kui kaua oodata (nt OpenAlex: Retry-After 38 s)
                ooteaeg = r.headers.get("Retry-After", "")
                time.sleep(min(int(ooteaeg) + 2, 120) if ooteaeg.isdigit() else oota * 2)
                raise RuntimeError("HTTP 429 (päringulimiit)")
            if r.status_code >= 500:
                raise RuntimeError(f"HTTP {r.status_code}")
            if r.status_code >= 400:
                # 4xx ei parane kordamisest
                raise PermissionError(f"HTTP {r.status_code}: {r.text[:200]}")
            return r.json() if kas_json else r.text
        except PermissionError as e:
            raise RuntimeError(str(e)) from None
        except Exception as e:  # noqa: BLE001
            viga = e
            time.sleep(oota * (k + 1))
    raise RuntimeError(f"{type(viga).__name__}: {str(viga)[:200]}")


def logkasv(uus, vana):
    return math.log((uus + 1e-9) / (vana + 1e-9)) if uus is not None and vana and vana > 0 else None


# ---------------------------------------------------------------- OpenAlex
OA_URL = "https://api.openalex.org/works"


def oa_par(extra):
    p = dict(extra)
    if KONTAKT:
        p["mailto"] = KONTAKT
    if OA_KEY:
        p["api_key"] = OA_KEY
    return p


def openalex_aastad(paring=None):
    y0 = TANA.year - 11
    f = f"from_publication_date:{y0}-01-01,to_publication_date:{TANA.year}-12-31"
    if paring:
        f = f"title_and_abstract.search:{paring}," + f
    d = hangi(OA_URL, oa_par({"filter": f, "group_by": "publication_year", "per_page": 200}), tries=5)
    loend = {}
    for g in d.get("group_by", []):
        try:
            loend[int(g["key"])] = int(g["count"])
        except (KeyError, ValueError, TypeError):
            pass
    return [[y, loend.get(y, 0)] for y in range(y0, TANA.year + 1)]


def openalex_top(paring):
    f = f"title_and_abstract.search:{paring},from_publication_date:{(TANA - dt.timedelta(days=365)).isoformat()}"
    d = hangi(OA_URL, oa_par({"filter": f, "sort": "cited_by_count:desc", "per_page": 4,
                             "select": "id,display_name,doi,publication_date,cited_by_count,primary_location"}), tries=5)
    out = []
    for w in d.get("results", []):
        if not w.get("display_name"):
            continue
        src = ((w.get("primary_location") or {}).get("source") or {}).get("display_name")
        out.append({"pealkiri": html.unescape(re.sub(r"<[^>]+>", "", w["display_name"])), "url": w.get("doi") or w.get("id"),
                    "kuupaev": w.get("publication_date"), "viiteid": w.get("cited_by_count", 0), "allikas": src})
    return out


def openalex_kasv(rida, kogu_rida):
    """Viimase täisaasta keskmine aastakasv (3 a, väikese baasi korral lühem periood),
    teaduse puhul võrrelduna kogu teaduskirjanduse kasvuga. Kasutatakse ka patentide jaoks."""
    d = dict(rida)
    k = dict(kogu_rida) if kogu_rida else {}
    y = TANA.year - 1
    for vahe in (3, 2, 1):
        if d.get(y - vahe, 0) >= 5 and d.get(y, 0) > 0:
            g = logkasv(d[y], d[y - vahe]) / vahe
            gk = (logkasv(k[y], k[y - vahe]) / vahe) if k.get(y - vahe) else 0.0
            return math.exp(g) - 1, g - gk
    return None, None


# ---------------------------------------------------------------- EPO OPS (patendid)
EPO_BASE = "https://ops.epo.org/3.2"
_epo = {"token": None, "aeg": 0.0, "viimane": 0.0, "vahe": 2.5}


def epo_token():
    if _epo["token"] and time.time() - _epo["aeg"] < 15 * 60:
        return _epo["token"]
    r = SESS.post(f"{EPO_BASE}/auth/accesstoken", data={"grant_type": "client_credentials"},
                  auth=(EPO_KEY, EPO_SECRET), timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"EPO autentimine ebaõnnestus: HTTP {r.status_code} {r.text[:150]}")
    _epo["token"], _epo["aeg"] = r.json()["access_token"], time.time()
    return _epo["token"]


def epo_get(tee, params):
    """EPO OPS päring. EPO annab vastuse päises X-Throttling-Control lubatud päringute arvu minutis
    (nt "search=green:30"); tempo kohandatakse selle järgi. ThrottlingControlQuota = minutipiirang
    (oota ja proovi uuesti), IndividualQuotaPerHour / RegisteredQuotaPerWeek = päris kvoot (katkesta)."""
    for k in range(5):
        oodata = _epo["vahe"] - (time.time() - _epo["viimane"])
        if oodata > 0:
            time.sleep(oodata)
        _epo["viimane"] = time.time()
        try:
            r = SESS.get(f"{EPO_BASE}/rest-services/{tee}", params=params, timeout=45,
                         headers={"Authorization": f"Bearer {epo_token()}", "Accept": "application/json"})
        except requests.RequestException as e:
            logi(f"    EPO ühenduse viga ({type(e).__name__}), proovin uuesti")
            time.sleep(15 * (k + 1))
            continue
        m = re.search(r"search=(\w+):(\d+)", r.headers.get("X-Throttling-Control", ""))
        if m and int(m.group(2)) > 0:
            _epo["vahe"] = max(2.2, 60 / int(m.group(2)) * 1.15)
            if m.group(1) in ("black", "red"):
                _epo["vahe"] = max(_epo["vahe"], 10)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 404:
            return None  # päringule vastavaid patente pole
        if r.status_code in (400, 401) and "token" in r.text.lower():
            _epo["token"] = None
            continue
        pohjus = r.headers.get("X-Rejection-Reason", "")
        if r.status_code == 403 and ("PerHour" in pohjus or "PerWeek" in pohjus):
            raise RuntimeError(f"EPO kvoot täis ({pohjus})")
        if r.status_code in (403, 429, 500, 503):
            logi(f"    EPO piirang ({pohjus or r.status_code}), ootan {30 * (k + 1)} s")
            _epo["vahe"] = max(_epo["vahe"], 4.0)
            time.sleep(30 * (k + 1))
            continue
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    raise RuntimeError("EPO ei vastanud (korduvad piirangud)")


def _loend(x):
    return x if isinstance(x, list) else ([x] if x else [])


def _tekst(x):
    return x.get("$") if isinstance(x, dict) else x


def epo_aastad(cql):
    out = []
    for y in range(TANA.year - 6, TANA.year):
        d = epo_get("published-data/search", {"q": f'({cql}) and pd within "{y}0101 {y}1231"', "Range": "1-1"})
        n = ((d or {}).get("ops:world-patent-data", {}).get("ops:biblio-search", {}).get("@total-result-count", 0))
        out.append([y, int(n)])
    return out


def epo_uued(cql):
    algus = (TANA - dt.timedelta(days=180)).strftime("%Y%m%d")
    d = epo_get("published-data/search/biblio", {"q": f'({cql}) and pd within "{algus} {TANA:%Y%m%d}"', "Range": "1-5"})
    tul = ((d or {}).get("ops:world-patent-data", {}).get("ops:biblio-search", {}).get("ops:search-result") or {})
    out = []
    for ed in _loend(tul.get("exchange-documents")):
        for e in _loend(ed.get("exchange-document")):
            b = e.get("bibliographic-data") or {}
            pealk = _loend(b.get("invention-title"))
            nimi = next((_tekst(t) for t in pealk if isinstance(t, dict) and t.get("@lang") == "en"), None) or (_tekst(pealk[0]) if pealk else None)
            ids = _loend((b.get("publication-reference") or {}).get("document-id"))
            kuup = next((_tekst(x.get("date")) for x in ids if isinstance(x, dict) and x.get("@document-id-type") == "docdb"), None)
            taotl = _loend(((b.get("parties") or {}).get("applicants") or {}).get("applicant"))
            taotleja = next((_tekst((a.get("applicant-name") or {}).get("name")) for a in taotl if isinstance(a, dict) and a.get("@data-format") == "epodoc"), None)
            pn = f"{e.get('@country', '')}{e.get('@doc-number', '')}{e.get('@kind', '')}"
            if nimi and pn:
                out.append({"pealkiri": str(nimi).strip().capitalize(), "url": f"https://worldwide.espacenet.com/patent/search?q=pn%3D{pn}",
                            "kuupaev": f"{kuup[:4]}-{kuup[4:6]}-{kuup[6:8]}" if kuup and len(kuup) == 8 else None,
                            "allikas": (str(taotleja).strip().rstrip(",").title() if taotleja else pn)})
    return out


# ---------------------------------------------------------------- GDELT
GD_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
_gd_viimane = [0.0]


def gdelt(params, tries=1):
    oodata = 10 - (time.time() - _gd_viimane[0])
    if oodata > 0:
        time.sleep(oodata)
    try:
        return hangi(GD_URL, params, tries=tries, oota=5, timeout=25)
    finally:
        _gd_viimane[0] = time.time()


def gdelt_ajarida(q):
    d = gdelt({"query": q, "mode": "timelinevol", "timespan": "3m", "format": "json"})
    paev = {}
    for x in ((d.get("timeline") or [{}])[0]).get("data", []):
        p = str(x.get("date", ""))[:8]
        if len(p) == 8:
            paev.setdefault(p, []).append(float(x.get("value", 0)))
    paevad = sorted(paev)
    vaartus = [stx.mean(paev[p]) for p in paevad]
    # nädalakeskmised graafiku jaoks (viimasest päevast tagasi)
    nadal = []
    for i in range(len(vaartus), 0, -7):
        tykk = vaartus[max(0, i - 7):i]
        if len(tykk) >= 4:
            nadal.append([f"{paevad[i-1][:4]}-{paevad[i-1][4:6]}-{paevad[i-1][6:]}", round(stx.mean(tykk), 5)])
    nadal.reverse()
    kasv = g = None
    if len(vaartus) >= 60:
        viim, eel = stx.mean(vaartus[-30:]), stx.mean(vaartus[-90:-30])
        if eel > 0:
            g = logkasv(viim, eel)
            kasv = viim / eel - 1
    return nadal, kasv, g


def gdelt_artiklid(q):
    d = gdelt({"query": f"{q} sourcelang:english", "mode": "artlist", "maxrecords": 6, "timespan": "1m",
               "sort": "hybridrel", "format": "json"}, tries=2)
    out = []
    for a in d.get("articles", []):
        s = str(a.get("seendate", ""))
        out.append({"pealkiri": html.unescape(a.get("title", "")).strip(), "url": a.get("url"),
                    "kuupaev": f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) >= 8 else None, "allikas": a.get("domain")})
    return out


# ---------------------------------------------------------------- Wikipedia
def wiki(artikkel):
    lopp = TANA.replace(day=1) - dt.timedelta(days=1)
    algus = (lopp - dt.timedelta(days=800)).replace(day=1)
    url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
           f"{quote(artikkel, safe='')}/monthly/{algus:%Y%m%d}00/{lopp:%Y%m%d}00")
    d = hangi(url)
    rida = [[f"{i['timestamp'][:4]}-{i['timestamp'][4:6]}", int(i["views"])] for i in d.get("items", [])][-24:]
    kasv = g = None
    if len(rida) >= 15:
        viim = stx.mean(v for _, v in rida[-3:])
        eel = stx.mean(v for _, v in rida[-15:-3])
        if eel > 0:
            g = logkasv(viim, eel)
            kasv = viim / eel - 1
    return rida, kasv, g


# ---------------------------------------------------------------- Hacker News
def hn(q):
    nyyd = int(time.time())
    blokk = 91 * 86400
    rida = []
    for k in range(8, 0, -1):
        t1 = nyyd - (k - 1) * blokk
        t0 = t1 - blokk
        d = hangi("https://hn.algolia.com/api/v1/search",
                  {"query": q, "tags": "story", "numericFilters": f"created_at_i>{t0},created_at_i<={t1}", "hitsPerPage": 0})
        rida.append([dt.date.fromtimestamp(t1).isoformat(), int(d.get("nbHits", 0))])
    viim = sum(v for _, v in rida[-4:])
    eel = sum(v for _, v in rida[:4])
    kasv = g = None
    if viim + eel >= 8:
        g = math.log((viim + 1) / (eel + 1))
        kasv = (viim + 1) / (eel + 1) - 1
    return rida, kasv, g


# ---------------------------------------------------------------- Eurostat
ES_URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"


def eurostat(s):
    p = {"format": "JSON", "lang": "EN", **{k: str(v) for k, v in s["filtrid"].items()}}
    if s.get("alates"):
        p["sinceTimePeriod"] = str(s["alates"])
    return jsonstat_rida(hangi(ES_URL + s["tabel"], p))


def jsonstat_rida(d):
    ids, size = d["id"], d["size"]
    if "time" not in ids:
        raise ValueError("ajamõõde puudub")
    vabad = [f"{dim}={size[i]}" for i, dim in enumerate(ids) if dim != "time" and size[i] != 1]
    if vabad:
        raise ValueError("fikseerimata mõõtmed: " + ", ".join(vabad))
    tind = d["dimension"]["time"]["category"]["index"]
    val = d.get("value", {})
    hangi_v = (lambda i: val[i] if i < len(val) else None) if isinstance(val, list) else (lambda i: val.get(str(i)))
    rida = [[per, hangi_v(i)] for per, i in sorted(tind.items(), key=lambda x: x[1])]
    rida = [[p_, round(v, 3)] for p_, v in rida if v is not None]
    if not rida:
        raise ValueError("andmed puuduvad")
    return rida


# ---------------------------------------------------------------- Comext (Eesti väliskaubandus HS-koodide kaupa)
CX_URL = "https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409"


def comext(koodid):
    eksport, imp = {}, {}
    for kood in koodid:
        for voog, siht in (("2", eksport), ("1", imp)):
            d = hangi(CX_URL, {"format": "JSON", "reporter": "EE", "partner": "WORLD", "product": str(kood), "flow": voog,
                               "indicators": "VALUE_IN_EUROS", "freq": "A", "sinceTimePeriod": str(TANA.year - 9)})
            try:
                rida = jsonstat_rida(d)
            except ValueError:
                rida = []  # andmed puuduvad (nt kood uus või kaubandust pole)
            for per, v in rida:
                siht[int(per)] = siht.get(int(per), 0) + v
    aastad = sorted(set(eksport) | set(imp))
    if not aastad:
        raise ValueError("kaubandusandmeid ei leitud")
    mln = lambda x: round(x / 1e6, 2)
    rida = [[y, mln(eksport.get(y, 0) + imp.get(y, 0))] for y in aastad]
    # kasv tuhandetes eurodes (openalex_kasv nõuab baasaastal vähemalt 5 ühikut)
    k, g = openalex_kasv([[y, (eksport.get(y, 0) + imp.get(y, 0)) / 1e3] for y in aastad], None)
    return {"rida": rida, "eksport": [[y, mln(eksport.get(y, 0))] for y in aastad],
            "import": [[y, mln(imp.get(y, 0))] for y in aastad], "kasv": k, "g": g, "koodid": [str(x) for x in koodid]}


# ---------------------------------------------------------------- TED (ELi riigihanked)
TED_URL = "https://api.ted.europa.eu/v3/notices/search"
_ted = [0.0]


def ted_post(paring, valjad=None, limit=1, leht=1):
    viga = None
    for k in range(3):
        oodata = 0.6 - (time.time() - _ted[0])
        if oodata > 0:
            time.sleep(oodata)
        _ted[0] = time.time()
        try:
            r = SESS.post(TED_URL, json={"query": paring, "fields": valjad or ["publication-number"], "limit": limit, "page": leht}, timeout=60)
        except requests.RequestException as e:
            viga = e
            time.sleep(5 * (k + 1))
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503, 504):
            viga = f"HTTP {r.status_code}"
            time.sleep(10 * (k + 1))
            continue
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    raise RuntimeError(f"TED ei vastanud ({viga})")


def _ted_tekst(x, keeled=("est", "eng")):
    if isinstance(x, dict):
        for k in keeled:
            if x.get(k):
                v = x[k]
                return v[0] if isinstance(v, list) else v
        v = next(iter(x.values()), "")
        return v[0] if isinstance(v, list) and v else v
    return x[0] if isinstance(x, list) and x else (x or "")


def ted(q):
    # NB! TED-i otsingus käitub OR ühe FT~( ) sulgude sees nagu AND, seega iga fraas saab oma FT-tingimuse
    fraasid = re.findall(r'"([^"]+)"', q) or [q.strip()]
    ft = "(" + " OR ".join(f'FT~("{f}")' for f in fraasid) + ")"
    rida, ee = [], []
    for y in range(TANA.year - 5, TANA.year):
        per = f"publication-date>={y}0101 AND publication-date<={y}1231"
        rida.append([y, int(ted_post(f"{ft} AND {per}").get("totalNoticeCount", 0))])
        ee.append([y, int(ted_post(f"{ft} AND buyer-country=EST AND {per}").get("totalNoticeCount", 0))])
    k, g = openalex_kasv(rida, None)
    q2 = f"{ft} AND buyer-country=EST AND publication-date>={(TANA - dt.timedelta(days=365)):%Y%m%d}"
    n = int(ted_post(q2).get("totalNoticeCount", 0))
    uued = []
    if n:
        d = ted_post(q2, ["publication-number", "notice-title", "buyer-name", "publication-date"], limit=5, leht=max(1, math.ceil(n / 5)))
        for t in reversed(d.get("notices", [])):
            pealk = str(_ted_tekst(t.get("notice-title"), ("est", "eng")))
            osad = pealk.split(" – ")
            uued.append({"pealkiri": osad[-1] if len(osad) >= 3 else pealk, "url": f"https://ted.europa.eu/et/notice/-/detail/{t.get('publication-number')}",
                         "kuupaev": str(t.get("publication-date", ""))[:10], "allikas": str(_ted_tekst(t.get("buyer-name")))})
    return {"rida": rida, "ee": ee, "kasv": k, "g": g, "ee_12k": n, "uued": uued}


# ---------------------------------------------------------------- SEC EDGAR (USA börsiettevõtete 10-K aastaaruanded)
_sec = [0.0]


def sec_get(params):
    ua = f"MKM-trendiradar {KONTAKT}" if KONTAKT else "MKM-trendiradar https://github.com/karel150/trendiradar"
    viga = None
    for k in range(4):
        oodata = 0.25 - (time.time() - _sec[0])
        if oodata > 0:
            time.sleep(oodata)
        _sec[0] = time.time()
        try:
            r = SESS.get("https://efts.sec.gov/LATEST/search-index", params=params, headers={"User-Agent": ua}, timeout=45)
        except requests.RequestException as e:
            viga = e
            time.sleep(5 * (k + 1))
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503):
            viga = f"HTTP {r.status_code}"
            time.sleep(10 * (k + 1))
            continue
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:150]}")
    raise RuntimeError(f"SEC ei vastanud ({viga})")


def sec(q):
    rida = []
    for y in range(TANA.year - 6, TANA.year):
        d = sec_get({"q": q, "forms": "10-K", "dateRange": "custom", "startdt": f"{y}-01-01", "enddt": f"{y}-12-31"})
        rida.append([y, int(((d.get("hits") or {}).get("total") or {}).get("value", 0))])
    k, g = openalex_kasv(rida, None)
    d = sec_get({"q": q, "forms": "10-K", "dateRange": "custom", "startdt": (TANA - dt.timedelta(days=365)).isoformat(), "enddt": TANA.isoformat()})
    hits = sorted((d.get("hits") or {}).get("hits", []), key=lambda h: (h.get("_source") or {}).get("file_date", ""), reverse=True)
    uued, nahtud = [], set()
    for h in hits:
        s_ = h.get("_source") or {}
        if not s_.get("ciks") or s_.get("adsh") in nahtud or ":" not in h.get("_id", ""):
            continue
        nahtud.add(s_.get("adsh"))
        nimi = re.sub(r"\s*\(CIK[^)]*\)\s*$", "", (s_.get("display_names") or ["?"])[0]).strip()
        uued.append({"pealkiri": nimi, "url": f"https://www.sec.gov/Archives/edgar/data/{int(s_['ciks'][0])}/{s_['adsh'].replace('-', '')}/{h['_id'].split(':', 1)[1]}",
                     "kuupaev": s_.get("file_date"), "allikas": "10-K aastaaruanne"})
        if len(uued) >= 5:
            break
    return {"rida": rida, "kasv": k, "g": g, "uued": uued}


# ---------------------------------------------------------------- CORDIS (Horisont 2020 ja Horisont Euroopa projektid)
CORDIS_URLID = {"H2020": "https://cordis.europa.eu/data/cordis-h2020projects-csv.zip",
                "Horisont Euroopa": "https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip"}


def cordis_projektid():
    import csv
    import io
    import tempfile
    import zipfile
    csv.field_size_limit(10 ** 8)
    out = []
    for prog, u in CORDIS_URLID.items():
        vahem = Path(tempfile.gettempdir()) / f"cordis-{prog.replace(' ', '_')}.zip"
        if not vahem.exists() or time.time() - vahem.stat().st_mtime > 86400:
            r = SESS.get(u, timeout=600)
            r.raise_for_status()
            vahem.write_bytes(r.content)
        z = zipfile.ZipFile(vahem)
        ee = set()
        with z.open("organization.csv") as f:
            for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", errors="replace"), delimiter=";"):
                if row.get("country") == "EE":
                    ee.add(row.get("projectID"))
        with z.open("project.csv") as f:
            for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", errors="replace"), delimiter=";"):
                try:
                    raha = float((row.get("ecMaxContribution") or "0").replace(",", "."))
                except ValueError:
                    raha = 0.0
                out.append({"id": row.get("id"), "akronuum": row.get("acronym") or "", "pealkiri": row.get("title") or "",
                            "tekst": " ".join(row.get(k) or "" for k in ("title", "objective", "keywords")).lower(),
                            "algus": (row.get("startDate") or "")[:10], "raha": raha, "ee": row.get("id") in ee, "programm": prog})
    logi(f"CORDIS: {len(out)} projekti")
    return out


def cordis_signaal(projektid, fraasid):
    fr = [f.lower() for f in fraasid if len(f) >= 4]
    if not fr:
        raise ValueError("päringust ei leitud fraase (lisa paringud.cordis)")
    leitud = [p_ for p_ in projektid if any(f in p_["tekst"] for f in fr)]
    aastad = list(range(2014, TANA.year + 1))
    arv, raha = {y: 0 for y in aastad}, {y: 0.0 for y in aastad}
    for p_ in leitud:
        try:
            y = int(p_["algus"][:4])
        except ValueError:
            continue
        if y in arv:
            arv[y] += 1
            raha[y] += p_["raha"]
    rida = [[y, arv[y]] for y in aastad]
    k, g = openalex_kasv(rida, None)
    uued = sorted(leitud, key=lambda p_: p_["algus"], reverse=True)[:5]
    return {"rida": rida, "kasv": k, "g": g, "raha_mln": [[y, round(raha[y] / 1e6, 1)] for y in aastad],
            "projekte": len(leitud), "ee_projekte": sum(1 for p_ in leitud if p_["ee"]),
            "uued": [{"pealkiri": p_["pealkiri"], "url": f"https://cordis.europa.eu/project/id/{p_['id']}", "kuupaev": p_["algus"],
                      "allikas": f"{p_['akronuum']} · {p_['programm']}" + (" · Eesti osaleb" if p_["ee"] else "")} for p_ in uued]}


# ---------------------------------------------------------------- RSS
def rss(voog):
    # varu_url: teine aadress juhuks, kui esimene ei vasta või on tühi
    f, viga = None, ValueError("kirjeid ei leitud")
    for url in filter(None, (voog["url"], voog.get("varu_url"))):
        try:
            f = feedparser.parse(hangi(url, kas_json=False, tries=3, oota=4))
            if f.entries:
                break
        except Exception as e:  # noqa: BLE001
            viga = e
    if not f or not f.entries:
        raise viga
    out = []
    for e in f.entries[:50]:
        aeg = e.get("published_parsed") or e.get("updated_parsed")
        kokk = re.sub(r"<[^>]+>", " ", e.get("summary", "") or "")
        kokk = re.sub(r"\s+", " ", html.unescape(kokk)).strip()
        out.append({"pealkiri": re.sub(r"\s+", " ", html.unescape(e.get("title", ""))).strip(), "url": e.get("link"),
                    "kuupaev": dt.date(*aeg[:3]).isoformat() if aeg else None,
                    "kokkuvote": kokk[:320] + ("…" if len(kokk) > 320 else ""), "voog": voog["nimi"], "kiht": voog.get("kiht")})
    return out


def markesona_regex(sonad):
    osad = []
    for s in sonad or []:
        s = str(s).strip()
        if not s:
            continue
        e = re.escape(s)
        # pikemad sõnad: eesti käänded lubatud (algusosa sobitus); lühikesed: täissõna
        osad.append(rf"(?<!\w){e}" if len(s) >= 6 else rf"(?<!\w){e}(?!\w)")
    return re.compile("|".join(osad), re.I) if osad else None


# ---------------------------------------------------------------- abifunktsioonid
def robust_z(vaartused):
    v = [x for x in vaartused.values() if x is not None]
    if len(v) < 4:
        return {}
    med = stx.median(v)
    mad = stx.median([abs(x - med) for x in v]) or (stx.pstdev(v) or 1.0)
    return {k: max(-3.0, min(3.0, (x - med) / (1.4826 * mad))) for k, x in vaartused.items() if x is not None}


def loe_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def on_varske(andmed, paevi=35):
    """Kas varasem seis mahub igakuise uuenduse tsüklisse (siis pole see vananenud)."""
    try:
        return (TANA - dt.date.fromisoformat(andmed["seisuga"])).days <= paevi
    except (KeyError, TypeError, ValueError):
        return False


def eelmine_snapshot():
    if not AJALUGU.exists():
        return None
    # võrdlus vähemalt 6 päeva vanema ülevaatega (viimane varasem täisuuendus)
    piir = (TANA - dt.timedelta(days=6)).isoformat()
    failid = sorted(f for f in AJALUGU.glob("*.json") if f.stem <= piir)
    return loe_json(failid[-1]) if failid else None


def kontrolli_seadistus(sig):
    vead = []
    idd = set()
    for i, s in enumerate(sig):
        nimi = s.get("id") or f"#{i+1}"
        if not s.get("id"):
            vead.append(f"{nimi}: id puudub")
        if s.get("id") in idd:
            vead.append(f"{nimi}: id kordub")
        idd.add(s.get("id"))
        if s.get("sektor") not in SEKTORID:
            vead.append(f"{nimi}: tundmatu sektor '{s.get('sektor')}'")
        if s.get("tyyp") not in TYYBID:
            vead.append(f"{nimi}: tundmatu tüüp '{s.get('tyyp')}'")
        if s.get("horisont") not in (0, 1, 2, 3):
            vead.append(f"{nimi}: horisont peab olema 0–3")
        for k in ("moju", "ebakindlus"):
            if s.get(k) not in (1, 2, 3):
                vead.append(f"{nimi}: {k} peab olema 1–3")
    if vead:
        logi("Seadistuse vead:\n  " + "\n  ".join(vead))
        sys.exit(2)


# ---------------------------------------------------------------- näidisandmed
def naidis_allikad(s):
    r = random.Random(s["id"])
    tr = r.uniform(-0.25, 0.45)
    out = {}
    p = s.get("paringud") or {}
    if p.get("openalex"):
        b = r.uniform(80, 4000)
        rida = [[TANA.year - 11 + i, int(b * math.exp(tr * i) * r.uniform(0.9, 1.1))] for i in range(12)]
        rida[-1][1] = int(rida[-1][1] * 0.9)
        k, g = openalex_kasv(rida, [[y, 9e6 * 1.04 ** (y - 2015)] for y, _ in rida])
        out["openalex"] = {"rida": rida, "kasv": k, "g": g, "top": []}
    if p.get("patendid"):
        b = r.uniform(20, 900)
        rida = [[TANA.year - 8 + i, int(b * math.exp(tr * i) * r.uniform(0.9, 1.1))] for i in range(8)]
        k, g = openalex_kasv(rida, None)
        out["epo"] = {"rida": rida, "kasv": k, "g": g, "uued": []}
    if re.findall(r'"([^"]+)"', p.get("openalex", "")):
        rida = [[2014 + i, int(r.uniform(2, 60) * math.exp(tr * i / 2))] for i in range(TANA.year - 2013)]
        k, g = openalex_kasv(rida, None)
        out["cordis"] = {"rida": rida, "kasv": k, "g": g, "projekte": sum(v for _, v in rida), "ee_projekte": int(r.uniform(0, 20)), "uued": []}
    if s.get("hs"):
        rida = [[TANA.year - 9 + i, round(r.uniform(5, 200) * math.exp(tr * i / 3), 2)] for i in range(9)]
        k, g = openalex_kasv(rida, None)
        out["comext"] = {"rida": rida, "eksport": [[y, round(v * 0.4, 2)] for y, v in rida], "import": [[y, round(v * 0.6, 2)] for y, v in rida], "kasv": k, "g": g, "koodid": s["hs"]}
    if p.get("ted"):
        rida = [[TANA.year - 5 + i, int(r.uniform(20, 900) * math.exp(tr * i / 3))] for i in range(5)]
        k, g = openalex_kasv(rida, None)
        out["ted"] = {"rida": rida, "ee": [[y, int(v * 0.02)] for y, v in rida], "kasv": k, "g": g, "ee_12k": 3, "uued": []}
    if p.get("sec"):
        rida = [[TANA.year - 6 + i, int(r.uniform(5, 400) * math.exp(tr * i / 2))] for i in range(6)]
        k, g = openalex_kasv(rida, None)
        out["sec"] = {"rida": rida, "kasv": k, "g": g, "uued": []}
    if p.get("gdelt"):
        b = r.uniform(0.002, 0.08)
        rida = [[(TANA - dt.timedelta(weeks=12 - i)).isoformat(), round(b * math.exp(tr * i / 6) * r.uniform(0.8, 1.2), 5)] for i in range(13)]
        out["gdelt"] = {"rida": rida, "kasv": math.exp(tr / 2) - 1, "g": tr / 2, "artiklid": []}
    if p.get("wiki"):
        b = r.uniform(5000, 300000)
        rida = []
        for i in range(24):
            m = (TANA.replace(day=1) - dt.timedelta(days=30 * (24 - i))).strftime("%Y-%m")
            rida.append([m, int(b * math.exp(tr * i / 12) * r.uniform(0.85, 1.15))])
        out["wiki"] = {"rida": rida, "kasv": math.exp(tr * 0.6) - 1, "g": tr * 0.6}
    if p.get("hn"):
        rida = [[(TANA - dt.timedelta(days=91 * (7 - i))).isoformat(), int(r.uniform(5, 120) * math.exp(tr * i / 4))] for i in range(8)]
        out["hn"] = {"rida": rida, "kasv": math.exp(tr) - 1, "g": tr}
    return out


# ---------------------------------------------------------------- põhitöö
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ainult", help="komaga eraldatud signaalide id-d")
    ap.add_argument("--allikad", help="komaga eraldatud allikad: openalex,epo,cordis,gdelt,wiki,hn,comext,ted,sec,eurostat,rss")
    ap.add_argument("--naidis", action="store_true", help="sünteetilised näidisandmed, võrku ei kasutata")
    ap.add_argument("--radar", default="signaalid", help="radari seadistus failist config/<radar>.yaml (vaikimisi signaalid)")
    ap.add_argument("--valjund", help="väljundfail (vaikimisi docs/data/radar.json või docs/data/<radar>.json)")
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z0-9_-]+", a.radar):
        sys.exit("vigane radari nimi")
    global AJALUGU
    tyvi = "radar" if a.radar == "signaalid" else a.radar
    AJALUGU = VALJUND / ("ajalugu" if a.radar == "signaalid" else f"ajalugu-{a.radar}")
    if not a.valjund:
        # osaline käivitus ei kirjuta päris andmeid üle
        a.valjund = str(VALJUND / (f"{tyvi}_test.json" if a.ainult else f"{tyvi}.json"))

    toores = yaml.safe_load((CFG / f"{a.radar}.yaml").read_text(encoding="utf-8")) or []
    meta = {k: v for k, v in toores.items() if k != "signaalid"} if isinstance(toores, dict) else {}
    sig = (toores.get("signaalid") if isinstance(toores, dict) else toores) or []
    if meta.get("sektorid"):
        SEKTORID[:] = list(meta["sektorid"])
    cfg = yaml.safe_load((CFG / "allikad.yaml").read_text(encoding="utf-8")) or {}
    kontrolli_seadistus(sig)
    if a.ainult:
        valik = set(a.ainult.split(","))
        sig = [s for s in sig if s["id"] in valik]
    # EPO (patendid) ja GDELT on aeglased ning uuenevad ka oma töövoogudes; EPO käib ainult siis, kui see on eraldi nimetatud
    lubatud = set(a.allikad.split(",")) if a.allikad else set(KOIK_ALLIKAD) - {"epo"}
    if "epo" in lubatud and not (EPO_KEY and EPO_SECRET) and not a.naidis:
        lubatud.discard("epo")
        logi("EPO_KEY/EPO_SECRET puuduvad – patendikiht jäetakse vahele")
    kaalud = {**{k: 1.0 for k in HOO_ALLIKAD + TURU_ALLIKAD}, **(cfg.get("kaalud") or {})}

    eelmine = loe_json(a.valjund) or loe_json(VALJUND / f"{tyvi}.json") or {}
    if eelmine.get("naidisandmed"):
        eelmine = {}  # näidisandmeid ei kasutata kunagi päris andmete varuvariandina
    eel_sig = {s["id"]: s for s in eelmine.get("signaalid", [])}
    staatus = {k: {"ok": 0, "vana": 0, "viga": 0, "vead": []} for k in KOIK_ALLIKAD}

    jarjest = {k: 0 for k in staatus}
    keelatud = set()
    uuesti = []  # ebaõnnestunud päringud, mida proovitakse käivituse lõpus veel kord
    algus = time.time()

    def kirjuta_viga(allikas, kus, e):
        staatus[allikas]["viga"] += 1
        jarjest[allikas] = jarjest.get(allikas, 0) + 1
        piir = 3
        # RSS-vood on eri serverites ja üksteisest sõltumatud, neid ei katkestata
        if allikas != "rss" and jarjest[allikas] >= piir and allikas not in keelatud:
            keelatud.add(allikas)
            staatus[allikas]["vead"].append(f"katkestatud pärast {piir} järjestikust viga; ülejäänud signaalid kasutavad eelmist seisu")
            logi(f"  !! {allikas} katkestatud pärast {piir} järjestikust viga")
        if len(staatus[allikas]["vead"]) < 8:
            staatus[allikas]["vead"].append(f"{kus}: {str(e)[:180]}")
        logi(f"  ! {allikas} {kus}: {str(e)[:180]}")

    # kogu teaduskirjanduse kasv normaliseerimiseks
    oa_kogu = None
    if "openalex" in lubatud and not a.naidis:
        try:
            oa_kogu = openalex_aastad(None)
        except Exception as e:  # noqa: BLE001
            kirjuta_viga("openalex", "kogumaht", e)

    # CORDIS: kaks suurt CSV-arhiivi laaditakse üks kord ja sobitatakse kõigi signaalidega
    cordis_proj = None
    if "cordis" in lubatud and not a.naidis:
        try:
            cordis_proj = cordis_projektid()
        except Exception as e:  # noqa: BLE001
            kirjuta_viga("cordis", "allalaadimine", e)

    # Eurostat seeriad (üks kord, mitu signaali võivad sama kasutada)
    es_andmed = {}
    for kood, s in (cfg.get("eurostat") or {}).items():
        if "eurostat" not in lubatud or a.naidis:
            break
        if not any(x.get("eurostat") == kood for x in sig):
            continue
        try:
            es_andmed[kood] = {"nimi": s["nimi"], "yhik": s.get("yhik", ""), "tabel": s["tabel"], "rida": eurostat(s),
                               "seisuga": TANA.isoformat()}
            staatus["eurostat"]["ok"] += 1
            logi(f"Eurostat {kood}: {len(es_andmed[kood]['rida'])} vaatlust")
        except Exception as e:  # noqa: BLE001
            kirjuta_viga("eurostat", kood, e)

    # RSS-vood
    kirjed = []
    if "rss" in lubatud and not a.naidis:
        for voog in cfg.get("rss") or []:
            try:
                k = rss(voog)
                kirjed += k
                staatus["rss"]["ok"] += 1
                logi(f"RSS {voog['nimi']}: {len(k)} kirjet")
            except Exception as e:  # noqa: BLE001
                kirjuta_viga("rss", voog["nimi"], e)
                vanad = [k for k in eelmine.get("raportid") or [] if k.get("voog") == voog["nimi"]]
                if vanad:
                    kirjed += vanad
                    staatus["rss"]["vana"] += 1
    if not kirjed and eelmine.get("raportid"):
        kirjed = eelmine["raportid"]
        if "rss" in lubatud:
            staatus["rss"]["vana"] = 1
    # duplikaadid välja, uuemad ette
    nahtud = set()
    kirjed = [k for k in sorted(kirjed, key=lambda k: k.get("kuupaev") or "", reverse=True)
              if k.get("url") and not (k["url"] in nahtud or nahtud.add(k["url"]))]

    tulemus = []
    for s in sig:
        logi(f"[{s['id']}] {s['nimi']}  (+{time.time() - algus:.0f} s)")
        p = s.get("paringud") or {}
        eel_all = (eel_sig.get(s["id"]) or {}).get("allikad", {})
        allikad = naidis_allikad(s) if a.naidis else {}

        def kasuta(allikas, fn):
            if not a.naidis and allikas in lubatud and allikas in keelatud:
                uuesti.append((s["id"], allikas, fn, allikad, allikas in eel_all, False))
            if not a.naidis and allikas in keelatud and allikas in eel_all:
                allikad[allikas] = {**eel_all[allikas], "vananenud": True}
                staatus[allikas]["vana"] += 1
                return
            if a.naidis or allikas not in lubatud or allikas in keelatud:
                if not a.naidis and allikas in eel_all:
                    allikad[allikas] = eel_all[allikas]
                return
            try:
                t0 = time.time()
                allikad[allikas] = {**fn(), "seisuga": TANA.isoformat()}
                staatus[allikas]["ok"] += 1
                jarjest[allikas] = 0
                logi(f"  {allikas}: ok ({time.time() - t0:.1f} s)")
            except Exception as e:  # noqa: BLE001
                kirjuta_viga(allikas, s["id"], e)
                uuesti.append((s["id"], allikas, fn, allikad, allikas in eel_all, True))
                if allikas in eel_all:
                    allikad[allikas] = {**eel_all[allikas], "vananenud": True}
                    staatus[allikas]["vana"] += 1

        if p.get("openalex"):
            def _oa(p=p, eel_all=eel_all):  # seotud väärtused: kordus toimub pärast tsüklit
                rida = openalex_aastad(p["openalex"])
                k, g = openalex_kasv(rida, oa_kogu)
                try:
                    top = openalex_top(p["openalex"])
                except Exception:  # noqa: BLE001
                    top = (eel_all.get("openalex") or {}).get("top", [])
                return {"rida": rida, "kasv": k, "g": g, "top": top}
            kasuta("openalex", _oa)
        if p.get("patendid"):
            def _epo_(p=p, eel_all=eel_all):
                rida = epo_aastad(p["patendid"])
                k, g = openalex_kasv(rida, None)
                try:
                    uued = epo_uued(p["patendid"])
                except Exception:  # noqa: BLE001
                    uued = (eel_all.get("epo") or {}).get("uued", [])
                return {"rida": rida, "kasv": k, "g": g, "uued": uued}
            kasuta("epo", _epo_)
        if p.get("wiki"):
            def _wk(p=p):
                rida, k, g = wiki(p["wiki"])
                return {"rida": rida, "kasv": k, "g": g, "artikkel": p["wiki"]}
            kasuta("wiki", _wk)
        if p.get("hn"):
            def _hn(p=p):
                rida, k, g = hn(p["hn"])
                return {"rida": rida, "kasv": k, "g": g}
            kasuta("hn", _hn)

        fraasid = p.get("cordis") or re.findall(r'"([^"]+)"', p.get("openalex", ""))
        if fraasid:
            def _co(fraasid=fraasid):
                if cordis_proj is None:
                    raise RuntimeError("CORDIS andmed puuduvad")
                return cordis_signaal(cordis_proj, fraasid if isinstance(fraasid, list) else [fraasid])
            kasuta("cordis", _co)
        if s.get("hs"):
            kasuta("comext", lambda s=s: comext(s["hs"]))
        if p.get("ted"):
            kasuta("ted", lambda p=p: ted(p["ted"]))
        if p.get("sec"):
            kasuta("sec", lambda p=p: sec(p["sec"]))

        rx = markesona_regex(p.get("markesonad"))
        seotud = [k for k in kirjed if rx and rx.search(f"{k['pealkiri']} {k.get('kokkuvote', '')}")][:6] if rx else []

        es = None
        if s.get("eurostat"):
            es = es_andmed.get(s["eurostat"]) or (eel_sig.get(s["id"]) or {}).get("eurostat")
            if es and s["eurostat"] not in es_andmed and not a.naidis and "eurostat" in lubatud:
                es = {**es, "vananenud": True}

        tulemus.append({
            "id": s["id"], "nimi": s["nimi"], "sektor": SEKTORID.index(s["sektor"]), "tyyp": s["tyyp"],
            "horisont": s["horisont"], "moju": s["moju"], "ebakindlus": s["ebakindlus"],
            "kirjeldus": s.get("kirjeldus", ""), "moju_eestile": s.get("moju_eestile", ""), "valdkond": s.get("valdkond", ""),
            "paringud": {k: v for k, v in p.items() if k != "markesonad"},
            "lisa": {k: v for k, v in s.items() if k not in TUNTUD_VALJAD},
            "allikad": allikad, "raportid": seotud, "eurostat": es,
        })

    # GDELT eraldi ja ajaeelarvega: GitHubi jagatud IP-aadressid saavad GDELT-ilt sageli vastuse 429.
    # Ebaõnnestunud signaal läheb järjekorra lõppu ja seda proovitakse uuesti, kuni eelarve on täis.
    # Mis eelarvesse ei mahu, kasutab eelmist seisu ja on järgmisel käivitusel järjekorras eespool.
    # Viimase katse kuupäev (ka ebaõnnestunud) signaali kohta: muidu proovitakse igal käivitusel samu
    # andmeteta signaale, need saavad 429 ja ülejäänud ei jõua kunagi järjekorda.
    gdelt_proovitud = {k: v for k, v in (eelmine.get("gdelt_proovitud") or {}).items() if k in {s["id"] for s in sig}}
    if not a.naidis:
        eelarve = float(os.environ.get("GDELT_EELARVE_MIN", "18")) * 60
        gd0 = time.time()

        def gdelt_jrk(ts):
            sid = ts[1]["id"]
            seis = ((eel_sig.get(sid) or {}).get("allikad", {}).get("gdelt") or {}).get("seisuga") or ""
            return max(seis, gdelt_proovitud.get(sid) or "")

        # alusta signaalidest, mida GDELT-ist on kõige kauem proovitud (andmete seis või viimane katse)
        jarjekord = [(t, s) for t, s in sorted(zip(tulemus, sig), key=gdelt_jrk) if (s.get("paringud") or {}).get("gdelt")]
        gdelt_viga, katseid = {}, {}
        jrk = list(jarjekord) if "gdelt" in lubatud else []
        jarjest_vigu = 0
        while jrk and time.time() - gd0 < eelarve:
            t, s = jrk.pop(0)
            sid, q = s["id"], s["paringud"]["gdelt"]
            eel = ((eel_sig.get(sid) or {}).get("allikad") or {}).get("gdelt")
            gdelt_proovitud[sid] = TANA.isoformat()
            katseid[sid] = katseid.get(sid, 0) + 1
            try:
                t1 = time.time()
                rida, k, g = gdelt_ajarida(q)
                if not rida:
                    raise ValueError("tühi ajarida (kontrolli päringut)")
                try:
                    art = gdelt_artiklid(q)
                except Exception:  # noqa: BLE001
                    art = (eel or {}).get("artiklid", [])
                t["allikad"]["gdelt"] = {"rida": rida, "kasv": k, "g": g, "artiklid": art, "seisuga": TANA.isoformat()}
                staatus["gdelt"]["ok"] += 1
                gdelt_viga.pop(sid, None)
                jarjest_vigu = 0
                logi(f"  gdelt {sid}: ok ({time.time() - t1:.1f} s, katse {katseid[sid]})")
            except Exception as e:  # noqa: BLE001
                gdelt_viga[sid] = str(e)[:180]
                jarjest_vigu += 1
                logi(f"  ! gdelt {sid}: {str(e)[:180]}")
                # päringulimiit ja ajalõpp on ajutised, muud vead (nt vigane päring) ei parane kordamisest
                if katseid[sid] < (20 if re.search(r"429|Timeout|Connection|HTTP 5", str(e)) else 2):
                    jrk.append((t, s))
                if jarjest_vigu % 8 == 0 and eelarve - (time.time() - gd0) > 900:
                    logi("  gdelt: 8 järjestikust viga, paus 3 min")
                    time.sleep(180)
        for t, s in jarjekord:
            if (t["allikad"].get("gdelt") or {}).get("rida"):
                continue
            eel = ((eel_sig.get(s["id"]) or {}).get("allikad") or {}).get("gdelt")
            if not eel:
                continue
            eel = {k: v for k, v in eel.items() if k != "vananenud"}
            if on_varske(eel) and s["id"] not in gdelt_viga:
                t["allikad"]["gdelt"] = eel  # seekord ei proovitud, seis on alla kuu vana
            else:
                t["allikad"]["gdelt"] = {**eel, "vananenud": True}
                staatus["gdelt"]["vana"] += 1
        staatus["gdelt"]["viga"] = len(gdelt_viga)
        staatus["gdelt"]["vead"] = [f"{k}: {v}" for k, v in list(gdelt_viga.items())[:8]]
        if "gdelt" in lubatud and len(katseid) < len(jarjekord):
            staatus["gdelt"]["vead"].append(f"ajaeelarve ({eelarve / 60:.0f} min) täis; {len(jarjekord) - len(katseid)} signaali seekord ei proovitud")

    # teine katse allikatele, mis esimesel korral ei vastanud (päringulimiidid ja serverivead on enamasti ajutised)
    if uuesti:
        logi(f"Proovin uuesti {len(uuesti)} ebaõnnestunud päringut")
        time.sleep(60)
        jarjest2, alles = {}, {}
        for sid, allikas, fn, siht, oli_vana, oli_viga in uuesti:
            if jarjest2.get(allikas, 0) >= 3:
                alles[allikas] = alles.get(allikas, 0) + 1
                continue
            try:
                siht[allikas] = {**fn(), "seisuga": TANA.isoformat()}
            except Exception as e:  # noqa: BLE001
                jarjest2[allikas] = jarjest2.get(allikas, 0) + 1
                alles[allikas] = alles.get(allikas, 0) + 1
                logi(f"  ! {allikas} {sid} (teine katse): {str(e)[:180]}")
                continue
            jarjest2[allikas] = 0
            st = staatus[allikas]
            st["ok"] += 1
            st["vana"] -= int(oli_vana)
            st["viga"] -= int(oli_viga)
            st["vead"] = [v for v in st["vead"] if not v.startswith(f"{sid}: ")]
            logi(f"  {allikas} {sid}: ok teisel katsel")
        for allikas in {x[1] for x in uuesti} - set(alles):
            # kõik signaalid said andmed, katkestamise teade enam ei kehti
            staatus[allikas]["vead"] = [v for v in staatus[allikas]["vead"] if not v.startswith("katkestatud")]

    # hoo skoor: iga allika kasvumõõdik standardiseeritakse signaalide vahel (robustne z), kaalutud keskmine.
    # "hoog" = tähelepanu ja teadmus (teadus, patendid, ELi projektid, meedia, Wikipedia, HN),
    # "turuhoog" = turg ja kasutuselevõtt (Eesti väliskaubandus, ELi hanked, USA ettevõtete aastaaruanded).
    def skoor(allikad_):
        z = {src: robust_z({t["id"]: (t["allikad"].get(src) or {}).get("g") for t in tulemus}) for src in allikad_}
        for t in tulemus:
            osad = {src: round(z[src][t["id"]], 2) for src in allikad_ if t["id"] in z[src] and kaalud.get(src, 0) > 0}
            vaartus = None
            if osad:
                kesk = sum(osad[k] * kaalud[k] for k in osad) / sum(kaalud[k] for k in osad)
                vaartus = int(round(max(0, min(100, 50 + 15 * kesk))))
            yield t, vaartus, osad

    for t, v, osad in list(skoor(HOO_ALLIKAD)):
        t["hoog"], t["hoo_osad"] = v, osad
    for t, v, osad in list(skoor(TURU_ALLIKAD)):
        t["turuhoog"], t["turu_osad"] = v, osad

    # muutus võrreldes eelmise ülevaatega
    snap = eelmine_snapshot()
    for t in tulemus:
        t["uus"] = bool(snap) and t["id"] not in snap.get("signaalid", {})
        vana = ((snap or {}).get("signaalid", {}).get(t["id"]) or {})
        t["hoo_muutus"] = (t["hoog"] - vana["hoog"]) if t["hoog"] is not None and vana.get("hoog") is not None else None
        t["horisont_muutus"] = (vana["horisont"] - t["horisont"]) if vana.get("horisont") is not None else 0
        m = t["hoo_muutus"]
        t["suund"] = None if m is None else ("kiireneb" if m >= 8 else "aeglustub" if m <= -8 else "stabiilne")

    # allikad, mida seekord ei käivitatud, säilitavad eelmise seisu kirjelduse
    for k in staatus:
        if k not in lubatud and k in (eelmine.get("allikad_staatus") or {}):
            staatus[k] = eelmine["allikad_staatus"][k]

    vaarskeid = sum(v["ok"] for k, v in staatus.items() if k in HOO_ALLIKAD)
    if not a.naidis and vaarskeid == 0 and any(k in lubatud for k in HOO_ALLIKAD) and a.allikad != "gdelt":
        logi("VIGA: ükski hoo allikas ei vastanud. Faili ei kirjutata üle.")
        logi(json.dumps(staatus, ensure_ascii=False, indent=1))
        sys.exit(1)

    vastus = {
        "uuendatud": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "naidisandmed": bool(a.naidis),
        "radar": a.radar, "pealkiri": meta.get("pealkiri"), "kirjeldus": meta.get("kirjeldus"), "yksus": meta.get("yksus"),
        "sektorid": SEKTORID, "horisondid": HORISONDID, "kaalud": kaalud,
        "eelmine_ylevaade": (snap or {}).get("kuupaev"),
        "allikad_staatus": staatus,
        "gdelt_proovitud": gdelt_proovitud,
        "signaalid": tulemus,
        "raportid": [{**k, "signaalid": [t["id"] for t in tulemus if any(r["url"] == k["url"] for r in t["raportid"])]}
                     for k in kirjed[:80]],
    }
    Path(a.valjund).parent.mkdir(parents=True, exist_ok=True)
    Path(a.valjund).write_text(json.dumps(vastus, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if not a.naidis and not a.ainult and not a.allikad:
        AJALUGU.mkdir(parents=True, exist_ok=True)
        (AJALUGU / f"{TANA.isoformat()}.json").write_text(json.dumps({
            "kuupaev": TANA.isoformat(),
            "signaalid": {t["id"]: {"hoog": t["hoog"], "turuhoog": t["turuhoog"], "horisont": t["horisont"], "moju": t["moju"]} for t in tulemus},
        }, ensure_ascii=False, indent=1), encoding="utf-8")

    logi("\nAllikate seis:")
    for k, v in staatus.items():
        logi(f"  {k:9s} ok={v['ok']:3d}  vana={v['vana']:3d}  viga={v['viga']:3d}")
    logi(f"Kirjutatud: {a.valjund}")


if __name__ == "__main__":
    main()
