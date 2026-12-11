import requests, json, io, zipfile, csv
S=requests.Session(); S.headers["User-Agent"]="MKM-trendiradar/1.0 (+https://github.com/karel150/trendiradar)"
def show(t,r): print("=== ",t, r.status_code, r.headers.get("content-type"), r.headers.get("content-length")); print(r.text[:1500] if 'zip' not in (r.headers.get("content-type") or '') else '(zip)')
for body in [
  {"query":'FT~"drone" AND publication-date>=20250101 AND publication-date<=20251231',"fields":["publication-number","buyer-country","notice-title","publication-date"],"limit":2,"page":1,"scope":"ALL","paginationMode":"PAGE_NUMBER"},
  {"query":'FT~("drone") AND buyer-country=EST AND publication-date>=20250101 AND publication-date<=20251231',"fields":["publication-number","notice-title","links"],"limit":2,"page":1},
]:
    r=S.post("https://api.ted.europa.eu/v3/notices/search",json=body,timeout=60); show("TED "+body["query"],r)
for u in ["https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip","https://cordis.europa.eu/data/cordis-h2020projects-csv.zip"]:
    r=S.get(u,timeout=180); print("=== ",u,r.status_code,r.headers.get("content-type"),len(r.content))
    if r.status_code==200:
        z=zipfile.ZipFile(io.BytesIO(r.content)); print(z.namelist())
        for n in z.namelist():
            if n.endswith("project.csv") or n.endswith("organization.csv"):
                t=z.read(n).decode("utf-8","replace"); print(n, t[:700].replace("\n"," | "))
