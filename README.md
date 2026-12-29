# MKM trendiradar

Tulevikuseire (horizon scanning) trendiradar Majandus- ja Kommunikatsiooniministeeriumi tarbeks. Signaalid paiknevad kuues STEEPV-sektoris ja neljal ajahorisondi ringil. Iga signaali **hoog** arvutatakse päris andmeallikatest ja uueneb kord kuus GitHub Actionsiga.

**Vaade:** https://karel150.github.io/trendiradar/
**Manustatav vaade:** https://karel150.github.io/trendiradar/?embed=1

## Radarid

| Radar | Seadistus | Andmed | Vaade |
|---|---|---|---|
| Tulevikuseire signaalid (STEEPV, 30 signaali) | `config/signaalid.yaml` | `docs/data/radar.json` | [ava](https://karel150.github.io/trendiradar/) |
| Tehnoloogiaradar (20 tehnoloogiagruppi, 4 valdkonda) | `config/tehnoloogiad.yaml` | `docs/data/tehnoloogiad.json` | [ava](https://karel150.github.io/trendiradar/?radar=tehnoloogiad) |

Tehnoloogiaradari valdkonnad: digitehnoloogiad (T01–T08), bio- ja tervisetehnoloogiad (T09–T12), energiatehnoloogiad (T13–T16), materjalid ja tootmine (T17–T20). Detailvaade näitab ingliskeelset nimetust, tehnoloogiat nimetavaid ülevaateid (JRC, McKinsey, Stanford, WEF) ja lähimaid TAIE fookusvaldkondi. **Horisont, mõju ja ebakindlus on tehnoloogiaradaris esialgne hinnang ja vajab analüütiku ülevaatust.**

Uue radari lisamiseks loo `config/<nimi>.yaml` (vt `tehnoloogiad.yaml` struktuuri: `pealkiri`, `kirjeldus`, `yksus`, `sektorid`, `signaalid`), lisa nimi töövoogude `for r in ...` tsüklitesse ja `docs/index.html` loendisse `RADARID`.

## Kuidas see töötab

| Kiht | Ajahorisont | Allikas | Mida mõõdetakse |
|---|---|---|---|
| Teadus | 3–7 a | [OpenAlex](https://openalex.org) | teadustööde arv aastas, 3 a aastakasv võrreldes kogu teaduskirjanduse kasvuga; viimase aasta enimviidatud tööd |
| ELi projektid | 2–5 a | [CORDIS](https://cordis.europa.eu/projects) (Horisont 2020, Horisont Euroopa) | alustatud projektide arv aastas (pealkiri, eesmärk, märksõnad), ELi rahastus, Eesti osalus; uusimad projektid |
| Patendid | 2–5 a | [EPO Open Patent Services](https://www.epo.org/en/searching-for-patents/data/web-services/ops) | avaldatud patendidokumentide arv aastas (pealkiri ja kokkuvõte), 3 a aastakasv; viimase 6 kuu patendid Espaceneti linkidega |
| Meedia | 0–18 kuud | [GDELT 2.0 DOC API](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/) | teema osakaal globaalsest meediakajastusest, viimased 30 p vs eelnevad 60 p; värsked artiklid |
| Avalik tähelepanu | 0–12 kuud | [Wikimedia pageviews](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/) | ingliskeelse Wikipedia artikli vaatamised, viimased 3 kuud vs eelnevad 12 |
| Tehnoloogiakogukond | 0–24 kuud | [Hacker News (Algolia)](https://hn.algolia.com/api) | lugude arv kvartalis, viimased 4 vs eelnevad 4 kvartalit |
| **Turg:** Eesti väliskaubandus | turuhoog | [Eurostat Comext](https://ec.europa.eu/eurostat/comext/newxtweb/) | Eesti eksport + import tehnoloogiaga seotud HS-koodides (nt akud 850760, droonid 8806) |
| **Turg:** ELi riigihanked | turuhoog | [TED Search API](https://docs.ted.europa.eu/api/latest/search.html) | hanketeadete arv aastas kogu ELis ja Eesti hankijatelt; Eesti viimase 12 kuu hanked |
| **Turg:** ettevõtete aruanded | turuhoog | [SEC EDGAR täistekstiotsing](https://efts.sec.gov/LATEST/search-index) | USA börsiettevõtete 10-K aastaaruannete arv, mis tehnoloogiat mainivad; viimased aruanded |
| Poliitika ja mõttekojad | 1–3 a | RSS: Arenguseire Keskus, Bruegel, EPRS, EKP, IMF, OECD, arXiv | uued raportid, sobitatud signaalide märksõnadega |
| Eesti majandus | kontrollkiht | [Eurostat](https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-introduction) | signaaliga seotud Eesti näitaja (tööstustoodang, vabad ametikohad, tootlikkus jne) |

**Hoog (0–100)**: iga allika kasvumõõdik (logaritmiline kasv) standardiseeritakse signaalide vahel robustse z-skooriga (mediaan ja MAD), kaalutakse (`config/allikad.yaml` → `kaalud`) ning teisendatakse skaalale `50 + 15 × z`. 50 tähendab signaalide mediaani, üle 50 kasvab tähelepanu teistest kiiremini. Hoog on suhteline, mitte absoluutne mõõdik.

**Turuhoog (0–100)** arvutatakse samamoodi, aga ainult turu kihi allikatest (Comext, TED, SEC). Kahe näitaja võrdlus vaates **Hoog × turuhoog** näitab, kas tähelepanu on jõudnud turule: palju tähelepanu, aga vähe turgu viitab pigem kaugemale horisondile.

**Tehnoloogia valmidustase (TRL)**: väljad `trl` ja `trl_allikas` kuvatakse detailvaates. IEA Clean Energy Technology Guide'il pole stabiilset avalikku allalaadimisaadressi, seega sisesta energiatehnoloogiate TRL sealt käsitsi (IEA uuendab seda kord aastas).

**Analüütiku hinnang**: sektor, tüüp, horisont, mõju ja ebakindlus on käsitsi määratud failis `config/signaalid.yaml`. Andmed ei määra horisonti, need näitavad, kas tähelepanu kasvab.

**Muutus**: igast täisuuendusest salvestatakse hetkeseis kausta `docs/data/ajalugu/`. Kui hoog kasvab eelmise ülevaatega võrreldes vähemalt 8 punkti, märgitakse signaal kiirenevaks.

**Vead ja vananenud andmed**: kui allikas ei vasta, proovitakse käivituse lõpus uuesti. Kui ka see ei õnnestu, kasutatakse eelmise uuenduse väärtust ning vaade näitab märget „vananenud“. Allikate seis on lehe jaluses.

## Signaalide muutmine

- **Olemasolev signaal**: muuda faili [`config/signaalid.yaml`](config/signaalid.yaml) otse GitHubis. Salvestamine käivitab andmete uuenduse automaatselt.
- **Uus signaal vormiga**: [Issues → New issue → Uus signaal](../../issues/new?template=uus-signaal.yml). Repo omaniku vorm lisatakse YAML-faili automaatselt, andmed uuenevad ja vorm suletakse.
- **Patendipäring** (`patendid`) on EPO CQL-süntaksis: `ta="digital twin" or ta="virtual twin"` (`ta` = pealkiri ja kokkuvõte, `or`/`and` väiketähtedega).
- **Päringute nõuanded**: OpenAlexis fraasid jutumärkides ja `OR` suurtähtedega; GDELT-is mitu terminit sulgudes, nt `("robotaxi" OR "autonomous taxi")`; Wikipedia artikli pealkiri alakriipsudega, nt `Small_modular_reactor`.

## Käsitsi uuendamine

Actions → **Uuenda trendiradarit** → Run workflow. Tavaline käivitus kestab umbes 30–45 minutit ega uuenda patente. Märgi `taielik`, et käivitada sama täisuuendus, mis toimub automaatselt iga kuu 1. kuupäeval (patendid, kõik allikad ja pikk meediakiht, kuni ~5 tundi).

**Meediakiht (GDELT)** uueneb igakuise täisuuenduse sees. GDELT piirab GitHubi jagatud IP-aadresside päringuid (HTTP 429), seega proovitakse ebaõnnestunud signaale uuesti, kuni ajaeelarve (100 minutit radari kohta) täis saab. Vahepeal saab meediakihti uuendada käsitsi töövooga **Uuenda meediaandmeid (GDELT)**.

Valikulised saladused (Settings → Secrets and variables → Actions):
- `KONTAKT_EPOST`: e-post OpenAlexi „polite pool“ ja SEC EDGARi jaoks (SEC nõuab päringutes kontaktandmeid).
- `OPENALEX_API_KEY`: tasuta OpenAlexi API võti suurema päevamahu jaoks.
- `EPO_KEY` ja `EPO_SECRET`: EPO OPS rakenduse Consumer Key ja Consumer Secret (patendikiht). Ilma nendeta jäetakse patendid vahele.

**Patendikiht (EPO)** uueneb samuti igakuise täisuuenduse sees. EPO lubab vaid umbes 5 otsingut minutis ja kogu kiht võtab ~25 minutit. Eraldi saab selle käivitada töövooga **Uuenda patendiandmeid (EPO)**.

Ühe allika eraldi uuendamiseks sisesta Run workflow aknas väljale `allikad` näiteks `epo`.

## Kohalik arendus

```bash
pip install -r requirements.txt
python scripts/kogu.py --naidis          # sünteetilised näidisandmed ilma võrguta
python scripts/kogu.py --ainult t1,m3    # osa signaale, kirjutab docs/data/radar_test.json
python scripts/kogu.py                   # täiskäivitus
cd docs && python -m http.server         # ava http://localhost:8000
```

## Lisamine majanduse dashboardile

**1. Iframe** (kõige lihtsam, Quarto või mis tahes HTML-leht). `radar=signaalid` või `radar=tehnoloogiad`; lisa `&ainult` radarivahetuse peitmiseks:

```html
<iframe src="https://karel150.github.io/trendiradar/?radar=tehnoloogiad&embed=1&teema=light"
        style="width:100%;height:1500px;border:0" loading="lazy" title="Trendiradar"></iframe>
```

**2. JavaScripti moodul** (sulandub lehe fondi ja paigutusega; andmed loetakse otse GitHub Pagesist):

```html
<div id="trendiradar"></div>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.6.0/dist/echarts.min.js"></script>
<script src="https://karel150.github.io/trendiradar/trendiradar.js"></script>
<script>
  TrendiRadar.mount('#trendiradar', {
    andmed: 'https://karel150.github.io/trendiradar/data/tehnoloogiad.json',   // või data/radar.json
    pealkiri: false,     // dashboardi vahekaardil pole eraldi pealkirja vaja
    teema: 'light'       // 'auto' | 'light' | 'dark'
  });
</script>
```

Kui leht laadib ECharts juba ise (nt echarts4r), jäta esimene `<script>` ära.

**3. Andmed R-is** (nt oma graafikute või tabelite jaoks):

```r
radar <- jsonlite::fromJSON("https://karel150.github.io/trendiradar/data/radar.json")
signaalid <- radar$signaalid[, c("id", "nimi", "horisont", "moju", "hoog", "suund")]
```

## Laiendamise ideed

- **CORDIS**: Horisont Euroopa projektide arv ja rahastus teemade kaupa.
- **Riigi Teataja ja EIS**: Eesti eelnõude ja VTK-de voog poliitikakihti.

## Litsentsid ja allikad

OpenAlexi andmed CC0. GDELT, Wikimedia, Hacker News, Eurostat ja RSS-voogude sisu kuulub vastavatele allikatele; vaade näitab pealkirju ja linke algallikale.
