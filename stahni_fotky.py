#!/usr/bin/env python3
"""
Stáhne fotky, na které odkazují stránky v ./rigpix_galerie/, a přepíše stránky na místní kopie.

  python3 stahni_fotky.py          # spusť po rigpix_galerie.py

- originály se ukládají do ./originaly/ (není v gitu, slouží jako cache – podruhé se nestahují)
- do ./rigpix_galerie/img/ jdou zmenšené WebP kopie (max 1600 px), aby se web vešel na GitHub Pages
- dlaždice, ke kterým se žádná fotka nenašla, se ze stránek odstraní
"""
import html, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "rigpix_galerie")
ORIG = os.path.join(ROOT, "originaly")
UA = {"User-Agent": "Mozilla/5.0 (rigpix-galerie; osobni pouziti)"}
ALT = ["png", "gif", "JPG"]          # stejné pořadí jako záložní onerror v rigpix_galerie.py
MAX = 1600
TILE = re.compile(r'<a href="([^"]+)" target=_blank><img src="[^"]+" alt="([^"]*)" title="[^"]*" loading=lazy( onerror="[^"]*")?></a>')


def orig_path(url):
    return os.path.join(ORIG, *urlparse(url).path.lstrip("/").split("/"))


def fetch(url):
    """Vrátí cestu k originálu, nebo None (404). Prázdný soubor .404 si pamatuje neexistující adresy."""
    p = orig_path(url)
    if os.path.exists(p):
        return p
    if os.path.exists(p + ".404"):
        return None
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for i in range(4):
        try:
            with urlopen(Request(url, headers=UA), timeout=40) as r:
                data = r.read()
            if not data or b"<html" in data[:200].lower():
                break
            with open(p + ".part", "wb") as f:
                f.write(data)
            os.replace(p + ".part", p)
            return p
        except HTTPError as e:
            if e.code in (403, 404, 410):
                break
            time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    else:
        print(f"  ! nepodařilo se: {url}", file=sys.stderr)
        return None   # síťová chyba – nezapamatovat jako 404, příště se zkusí znovu
    open(p + ".404", "w").close()
    return None


def local(url, fallback):
    """Najde existující variantu fotky a vrátí relativní cestu k WebP v rigpix_galerie/."""
    cands = [url] + ([re.sub(r"\.[^./]+$", "." + e, url) for e in ALT] if fallback else [])
    for u in cands:
        p = fetch(u)
        if not p:
            continue
        rel = "img/" + os.path.splitext(os.path.relpath(p, ORIG))[0].replace(os.sep, "/") + ".webp"
        dst = os.path.join(OUT, rel)
        if not os.path.exists(dst):
            try:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with Image.open(p) as im:
                    im.seek(0)
                    im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
                    im.thumbnail((MAX, MAX))
                    im.save(dst + ".part", "WEBP", quality=82, method=5)
                os.replace(dst + ".part", dst)
            except Exception as e:
                print(f"  ! nelze převést {u}: {e}", file=sys.stderr)
                continue
        return rel
    return None


def main():
    pages = sorted(f for f in os.listdir(OUT) if f.endswith(".html") and f != "index.html")
    jobs = {}
    for f in pages:
        for m in TILE.finditer(open(os.path.join(OUT, f), encoding="utf-8").read()):
            if m.group(1).startswith("http"):
                jobs[html.unescape(m.group(1))] = bool(m.group(3))
    print(f"{len(jobs)} fotek na {len(pages)} stránkách")

    res, done = {}, 0
    with ThreadPoolExecutor(6) as ex:
        for url, rel in zip(jobs, ex.map(lambda u: local(u, jobs[u]), jobs)):
            res[url] = rel
            done += 1
            if done % 250 == 0:
                print(f"  {done}/{len(jobs)}", flush=True)

    def tile(m):
        if not m.group(1).startswith("http"):
            return m.group(0)
        rel = res.get(html.unescape(m.group(1)))
        if not rel:
            return ""
        s, t = html.escape(rel, True), m.group(2)
        return f'<a href="{s}" target=_blank><img src="{s}" alt="{t}" title="{t}" loading=lazy></a>'

    for f in pages:
        p = os.path.join(OUT, f)
        doc = open(p, encoding="utf-8").read()
        new = TILE.sub(tile, doc)
        if new != doc:
            open(p, "w", encoding="utf-8").write(new)

    ok = sum(1 for v in res.values() if v)
    print(f"Hotovo: {ok} fotek staženo, {len(res) - ok} nenalezeno.")


if __name__ == "__main__":
    main()
