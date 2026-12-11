import requests,time
S=requests.Session(); S.headers["User-Agent"]="MKM-trendiradar/1.0"
P=' AND publication-date>=20250101 AND publication-date<=20251231'
for q in ['(FT~("drone") OR FT~("droon") OR FT~("unmanned aerial") OR FT~("mehitamata"))','(FT~("artificial intelligence") OR FT~("tehisintellekt") OR FT~("machine learning"))','(FT~("drone") OR FT~("droon") OR FT~("unmanned aerial") OR FT~("mehitamata")) AND buyer-country=EST']:
    r=S.post("https://api.ted.europa.eu/v3/notices/search",json={"query":q+P,"fields":["publication-number"],"limit":1,"page":1},timeout=60)
    print(q, r.status_code, r.json().get("totalNoticeCount") if r.ok else r.text[:200]); time.sleep(2)
