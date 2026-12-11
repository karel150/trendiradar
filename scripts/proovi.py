import requests
S=requests.Session(); S.headers["User-Agent"]="MKM-trendiradar/1.0"
P=' AND publication-date>=20250101 AND publication-date<=20251231'
qs=['FT~("artificial intelligence")','FT~("artificial intelligence" OR "machine learning")','FT~("artificial intelligence" OR "tehisintellekt" OR "machine learning")',
    'FT~"artificial intelligence"','FT~(artificial intelligence)','FT~("drone" OR "unmanned aerial")','FT~("drone" OR "droon" OR "unmanned aerial" OR "mehitamata")','FT~("drone")','FT~("droon")']
for q in qs:
    for extra in [{}, {"scope":"ALL"}]:
        b={"query":q+P,"fields":["publication-number"],"limit":1,"page":1,**extra}
        r=S.post("https://api.ted.europa.eu/v3/notices/search",json=b,timeout=60)
        print(q, extra, r.status_code, r.json().get("totalNoticeCount") if r.ok else r.text[:200])
