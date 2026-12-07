#!/usr/bin/env python3
"""
RigPix galerie – vygeneruje jednoduchou statickou galerii z https://www.rigpix.com

  python3 rigpix_galerie.py            # rychlý režim (název obrázku se odhadne z modelu)
  python3 rigpix_galerie.py --presne   # projde stránku každého modelu (pomalejší, i víc fotek na model)
  python3 rigpix_galerie.py --znacky drake,yaesu   # jen vybrané značky (název složky na RigPixu)

Výstup: složka ./rigpix_galerie/ – otevři index.html v prohlížeči.
Obrázky se načítají přímo z rigpix.com (nic se nestahuje na disk).
"""
import argparse, html, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

BASE = "https://www.rigpix.com/"
INDEX = BASE + "index.shtml"
UA = {"User-Agent": "Mozilla/5.0 (rigpix-galerie; osobni pouziti)"}
OUT = "rigpix_galerie"
CACHE = os.path.join(OUT, "_cache.json")


def get(url, tries=3):
    for i in range(tries):
        try:
            with urlopen(Request(url, headers=UA), timeout=30) as r:
                return r.read().decode("latin-1", "replace")
        except Exception as e:
            if i == tries - 1:
                print(f"  ! {url}: {e}", file=sys.stderr)
                return ""
            time.sleep(1.5 * (i + 1))


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.imgs, self._href, self._txt = [], [], None, []

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "a" and a.get("href"):
            self._href, self._txt = a["href"], []
        elif tag == "img" and a.get("src"):
            self.imgs.append(a["src"])

    def handle_data(self, d):
        if self._href is not None:
            self._txt.append(d)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join("".join(self._txt).split())))
            self._href = None


def parse(page_html):
    p = Links()
    p.feed(page_html)
    return p


BRANDS = """Icom / Inoue|icom/icom.htm
Kenwood / Trio|kenwood/kenwood.htm
Yaesu|yaesu/yaesu.htm
ADI|adi/adi.htm
AKD|akd/akd.htm
Alinco|alinco/alinco.htm
Anytone|anytone/anytone.htm
AOR|aor/aor.htm
Apache Labs|apachelabs/apachelabs.htm
Atlas Radio|atlas/atlas.htm
Azden|azden/azden.htm
Bando Radio|bando/bando.htm
Baofeng / BTech / Pofung|baofeng/baofeng.htm
Bearcat / Electra / Uniden|bearcat/unidenbearcat.htm
Belcom|belcom/belcom.htm
Braun Funktechnische Geräte|braun/braun.htm
Clegg|clegg/clegg.htm
Collins / Rockwell|collins/collins.htm
Commander|commander/commander.htm
DLS|dls/dls.htm
Dragon|dragon/dragon.htm
Drake|drake/drake.htm
Eddystone|eddystone/eddystone.htm
E.F.Johnson|efjohnson/efjohnson.htm
Eico|eico/eico.htm
Elad|elad/elad.htm
Elecraft|elecraft/elecraft.htm
Etón|eton/eton.htm
Expert Electronics|ee/ee.htm
FDK|fdk/fdk.htm
FlexRadio Systems|flexradio/flexradio.htm
Galaxy|galaxy/galaxy.htm
Geloso|geloso/geloso.htm
Gonset|gonset/gonset.htm
GRE / GRECOM|gre/gre.htm
Grundig|grundig/grundig.htm
Hallicrafters|hallicrafters/hallicrafters.htm
Hammarlund|hammarlund/hammarlund.htm
Handic|handic/handic.htm
Harvey-Wells|harveywells/harveywells.htm
Heathkit / Heath|heathkit/heathkit.htm
Hilberling|hilberling/hilberling.htm
JIM|jim/jim.htm
JRC|jrc/jrc.htm
Kantronics|kantronics/kantronics.htm
KDK|kdk/kdk.htm
K.W. Electronics|kw/kw.htm
Lafayette|lafayette/lafayette.htm
Lowe|lowe/lowe.htm
Marconi|marconi/marconi.htm
Maruhama|maruhama/maruhama.htm
Midland|midland/midland.htm
Minix|minix/minix.htm
Mizuho|mizuho/mizuho.htm
National Company / NRCI|national/national.htm
National / Panasonic|nationalpanasonic/natpan.htm
NCG|ncg/ncg.htm
Philips|philips/philips.htm
QYT|qyt/qyt.htm
Racal|racal/racal.htm
RadioShack / Realistic|rs-realistic/rs-realistic.htm
RCA|rca/rca.htm
Regency / RELM|regency/regency.htm
RFspace|rfspace/rfspace.htm
RFT / Teltow|teltow/teltow.htm
RME ElectroVoice|rme/rme.htm
Roberts|roberts/roberts.htm
Rohde & Schwarz|rohdeschwarz/rohdeschwarz.htm
Sangean|sangean/sangean.htm
Santec|santec/santec.htm
Semco Electronic / Semcoset|semcoset/semcoset.htm
Siemens|siemens/siemens.htm
Signal Communication Corp.|signalcommcorp/signalcommcorp.htm
Signal/One|signalone/signalone.htm
Sommerkamp|sommerkamp/sommerkamp.htm
Sony|sony/sony.htm
Standard|standard/standard.htm
Standard Radio & Telefon (SRT)|srt/srt.htm
Star Mfg. Co.|star/star.htm
Svensk Radio / Svera|svera/svera.htm
Swan / Cubic|swan/swan.htm
Tecsun|tecsun/tecsun.htm
Ten-Tec|tentec/tentec.htm
Tokyo Hy-Power|tokyohypower/tokyohypower.htm
Watkins-Johnson|wj/wj.htm
Whistler|whistler/whistler.htm
WiNRADiO|winradio/winradio.htm
Wouxun|wouxun/wouxun.htm
Xiegu|xiegu/xiegu.htm
Yupiteru|yupiteru/yupiteru.htm
Zastone|zastone/zastone.htm
Other ham radio brands|mischam/mischam.htm
Other receiver/scanner brands|miscrx/miscrx.htm"""


def brands():
    out = []
    for line in BRANDS.splitlines():
        name, path = line.split("|")
        out.append({"name": name, "dir": path.split("/")[0], "url": BASE + path})
    return out


def models(brand):
    page = brand["url"]
    d = page.rsplit("/", 1)[0] + "/"
    p = parse(get(page))
    out, seen = [], set()
    for href, txt in p.links:
        u = urljoin(page, href).split("#")[0]
        if not u.startswith(d) or not u.endswith((".htm", ".html")) or u == page:
            continue
        if "/" in u[len(d):] or u in seen or not txt:
            continue
        seen.add(u)
        out.append({"name": txt, "url": u})
    return out


def model_images(m):
    d = m["url"].rsplit("/", 1)[0] + "/"
    logo = d + d.rstrip("/").rsplit("/", 1)[1] + ".png"
    imgs = []
    for src in parse(get(m["url"])).imgs:
        u = urljoin(m["url"], src)
        if u.startswith(d) and u != logo and u.lower().endswith((".jpg", ".jpeg", ".png", ".gif", ".webp")):
            if u not in imgs:
                imgs.append(u)
    return imgs


def guess(m):
    return [m["url"].rsplit(".", 1)[0] + ".jpg"]


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#f4f4f2,#111);--ink:light-dark(#111,#eee);--card:light-dark(#fff,#1c1c1c)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
a{color:inherit}
.znacky{columns:14em;column-gap:2em;padding:24px max(4vw,16px);margin:0;list-style:none}
.znacky li{break-inside:avoid;padding:4px 0}.znacky a{text-decoration:none}.znacky a:hover{text-decoration:underline}
.zpet{position:fixed;top:10px;left:10px;z-index:2;background:var(--card);padding:6px 12px;border-radius:6px;text-decoration:none;box-shadow:0 1px 4px #0003}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px;padding:56px 12px 12px}
.g a{display:flex;align-items:center;justify-content:center;background:var(--card);border-radius:6px;aspect-ratio:4/3;overflow:hidden}
.g img{max-width:100%;max-height:100%;object-fit:contain}
"""

FALLBACK = ("this.dataset.n=(+this.dataset.n||0)+1;var e=['png','gif','JPG'][this.dataset.n-1];"
            "if(e){this.src=this.src.replace(/\\.[^.]+$/,'.'+e);this.parentNode.href=this.src}"
            "else{this.parentNode.remove()}")


def page(title, body):
    return (f"<!DOCTYPE html><html lang=cs><head><meta charset=utf-8>"
            f"<meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<meta name=referrer content=no-referrer><title>{html.escape(title)}</title>"
            f"<style>{CSS}</style></head><body>{body}</body></html>")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--presne", action="store_true", help="projít stránku každého modelu")
    ap.add_argument("--znacky", help="čárkou oddělené složky značek, např. drake,yaesu")
    ap.add_argument("--vlakna", type=int, default=6)
    a = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    cache = {}
    if os.path.exists(CACHE):
        cache = json.load(open(CACHE, encoding="utf-8"))

    bl = brands()
    if not bl:
        sys.exit("Nepodařilo se načíst seznam značek z RigPixu.")
    if a.znacky:
        want = {x.strip().lower() for x in a.znacky.split(",")}
        bl = [b for b in bl if b["dir"].lower() in want]

    for i, b in enumerate(bl, 1):
        print(f"[{i}/{len(bl)}] {b['name']}")
        ms = models(b)
        if a.presne:
            todo = [m for m in ms if m["url"] not in cache]
            with ThreadPoolExecutor(a.vlakna) as ex:
                for m, imgs in zip(todo, ex.map(model_images, todo)):
                    cache[m["url"]] = imgs
            json.dump(cache, open(CACHE, "w", encoding="utf-8"))
        tiles = []
        for m in ms:
            imgs = cache.get(m["url"]) if a.presne else guess(m)
            for src in imgs or []:
                s, t = html.escape(src, True), html.escape(m["name"], True)
                fb = "" if a.presne else f' onerror="{FALLBACK}"'
                tiles.append(f'<a href="{s}" target=_blank><img src="{s}" alt="{t}" title="{t}" loading=lazy{fb}></a>')
        b["count"] = len(tiles)
        body = f'<a class=zpet href="index.html">← značky</a><div class=g>{"".join(tiles)}</div>'
        with open(os.path.join(OUT, b["dir"] + ".html"), "w", encoding="utf-8") as f:
            f.write(page(b["name"], body))

    items = "".join(f'<li><a href="{html.escape(b["dir"])}.html">{html.escape(b["name"])}</a></li>' for b in bl)
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(page("Vysílačky", f"<ul class=znacky>{items}</ul>"))
    print(f"\nHotovo → {os.path.abspath(os.path.join(OUT, 'index.html'))}")


if __name__ == "__main__":
    main()
