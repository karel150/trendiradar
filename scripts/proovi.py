import requests, json
S=requests.Session(); S.headers["User-Agent"]="MKM-trendiradar/1.0 (+https://github.com/karel150/trendiradar)"
for q in ['FT~("software") AND buyer-country=EST AND publication-date>=20250101 AND publication-date<=20251231',
          'FT~("software") AND buyer-country IN (EST) AND publication-date>=20250101 AND publication-date<=20251231',
          'FT~("drone" OR "unmanned aerial") AND publication-date>=20250101 AND publication-date<=20251231',
          'FT~("artificial intelligence") AND place-of-performance=EST AND publication-date>=20240101']:
    r=S.post("https://api.ted.europa.eu/v3/notices/search",json={"query":q,"fields":["publication-number","notice-title","buyer-name","buyer-country","publication-date"],"limit":2,"page":1},timeout=60)
    print("=== ",q,r.status_code)
    try:
        d=r.json(); print("total",d.get("totalNoticeCount"))
        for n in d.get("notices",[]): print(json.dumps({k:v for k,v in n.items() if k!="links"},ensure_ascii=False)[:600])
        if "message" in d or "error" in d: print(r.text[:400])
    except Exception as e: print(r.text[:400])
