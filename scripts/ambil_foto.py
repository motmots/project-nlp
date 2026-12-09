"""Unduh foto ilustrasi masakan dari Wikimedia Commons ke public/img/m/<slug>.webp.

Satu foto per slug di api/foto.py. Lisensi bebas (CC0/CC BY/CC BY-SA/PD); kredit ditulis ke public/img/m/KREDIT.md.
Pilihan foto bisa dipaksa lewat PILIH (slug -> judul berkas Commons).

    python scripts/ambil_foto.py            # semua slug yang belum punya foto
    python scripts/ambil_foto.py sate soto  # slug tertentu (ditimpa)
"""
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from api.foto import KATEGORI, MASAKAN  # noqa: E402

KELUAR = ROOT / "public" / "img" / "m"
UA = {"User-Agent": "ResepinTugasKuliah/1.0 (student project; python-urllib)"}

# kata kunci Commons per slug (nama masakan Indonesia lebih kena daripada bahasa Inggris)
CARI = {
    "sate": "sate kambing", "tongseng": "tongseng", "rendang": "rendang", "gulai": "gulai kambing",
    "nasi-kebuli": "nasi kebuli", "nasi-goreng": "nasi goreng telur", "sop-iga": "sop iga", "soto": "soto ayam",
    "bakso": "bakso", "sop": "sop buntut", "mie": "mie goreng", "teriyaki": "yakiniku beef bowl",
    "lada-hitam": "black pepper beef", "steak": "beef steak", "semur": "semur daging", "iga": "iga bakar",
    "geprek": "ayam geprek", "nugget": "chicken katsu", "opor": "opor ayam", "ayam-bakar": "ayam bakar",
    "ayam-goreng": "ayam goreng kremes", "udang-tepung": "udang goreng tepung", "udang-saus": "udang saus",
    "cumi": "cumi goreng", "kepiting": "kepiting saus", "udang": "tumis udang", "pepes": "pepes ikan",
    "ikan-bakar": "ikan bakar", "ikan-kuah": "ikan asam pedas", "tongkol": "tongkol balado", "ikan": "ikan goreng",
    "martabak": "martabak telur", "dimsum": "siomay", "telur-balado": "telur balado", "telur-dadar": "telur dadar",
    "telur-ceplok": "telur mata sapi", "orak-arik": "scrambled eggs", "telur-kecap": "telur pindang",
    "mendoan": "tempe mendoan", "orek-tempe": "orek tempe", "tempe-bacem": "tempe bacem", "perkedel": "perkedel",
    "tahu-isi": "tahu isi", "sapo-tahu": "sapo tahu", "tahu-goreng": "tahu goreng", "kacang-panjang": "tumis kangkung",
    "balado": "ayam balado", "kecap": "ayam kecap",
    "k-ayam": "ayam penyet", "k-sapi": "daging sapi masakan", "k-kambing": "gulai kambing",
    "k-ikan": "pecel lele", "k-seafood": "udang balado", "k-telur": "telur balado", "k-tahu": "tahu goreng",
    "k-tempe": "tempe goreng", "k-umum": "nasi campur",
}
PILIH = {}  # slug -> "File:....jpg" bila hasil otomatis kurang pas
LISENSI = re.compile(r"^(CC0|CC BY|CC BY-SA|Public domain|PD)", re.I)


def get(url, coba=5):
    for n in range(coba):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or n == coba - 1:
                raise
            time.sleep(int(e.headers.get("Retry-After") or 0) or 10 * (n + 1))  # dibatasi Commons: tunggu lalu ulang


def cari(slug):
    if slug in PILIH:
        q = {"titles": PILIH[slug]}
    else:
        q = {"generator": "search", "gsrsearch": CARI[slug] + " filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 12}
    p = {"action": "query", "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 900,
         "iiextmetadatafilter": "LicenseShortName|Artist", "format": "json", **q}
    d = json.loads(get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(p)))
    hasil = sorted(d.get("query", {}).get("pages", {}).values(), key=lambda x: x.get("index", 0))
    kata = CARI[slug].lower().split()
    terbaik, skor_max = None, -1
    for h in hasil:
        i = (h.get("imageinfo") or [{}])[0]
        lis = i.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "")
        if not i.get("thumburl") or not LISENSI.match(lis) or i.get("width", 0) < 600:
            continue
        judul = h["title"].lower()
        if re.search(r"stamp|perangko|\bmbg\b|restaurant|resto|\.png$", judul):  # bukan foto masakan tunggal
            continue
        skor = sum(k in judul for k in kata) * 2 + (i["width"] >= i["height"]) - h.get("index", 0) * 0.1
        if skor > skor_max:
            terbaik, skor_max = (h["title"], i, lis), skor
    return terbaik


def main():
    KELUAR.mkdir(parents=True, exist_ok=True)
    slugs = sys.argv[1:] or [s for s, *_ in MASAKAN] + [s for s, _ in KATEGORI.values()]
    kredit_f = KELUAR / "kredit.json"
    kredit = json.loads(kredit_f.read_text(encoding="utf-8")) if kredit_f.exists() else {}
    for slug in slugs:
        if not sys.argv[1:] and (KELUAR / f"{slug}.webp").exists():
            continue
        h = cari(slug)
        if not h:
            print("TIDAK ADA", slug)
            continue
        judul, info, lis = h
        img = Image.open(io.BytesIO(get(info["thumburl"]))).convert("RGB")
        # potong ke 4:3 di tengah lalu kecilkan: cukup untuk kartu dan hero
        w, hh = img.size
        if w / hh > 4 / 3:
            nw = int(hh * 4 / 3); img = img.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, hh))
        else:
            nh = int(w * 3 / 4); img = img.crop((0, (hh - nh) // 2, w, (hh - nh) // 2 + nh))
        img.resize((800, 600), Image.LANCZOS).save(KELUAR / f"{slug}.webp", "WEBP", quality=78)
        artis = re.sub(r"<[^>]+>", "", info.get("extmetadata", {}).get("Artist", {}).get("value", "")).strip()
        kredit[slug] = {"berkas": judul, "url": info["descriptionurl"], "lisensi": lis, "pembuat": artis[:120]}
        print(f"{slug:16} {lis:14} {judul}")
        kredit_f.write_text(json.dumps(kredit, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(3)
    kredit_f.write_text(json.dumps(kredit, ensure_ascii=False, indent=1), encoding="utf-8")
    baris = [f"- `{s}.webp`: [{k['berkas']}]({k['url']}), {k['pembuat'] or 'tanpa nama'}, {k['lisensi']}"
             for s, k in sorted(kredit.items())]
    (KELUAR / "KREDIT.md").write_text("# Kredit foto\n\nFoto ilustrasi dari Wikimedia Commons, dipotong 4:3 dan dikecilkan. "
                                      "Bukan foto resep Cookpad aslinya.\n\n" + "\n".join(baris) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
