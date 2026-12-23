import json, re, html, calendar, time
from urllib.request import Request, urlopen
from urllib.parse import urlencode
import feedparser

ayar = json.load(open("kaynaklar.json", encoding="utf-8"))

def kalip(kelimeler):
    return re.compile(r"\b(" + "|".join(map(re.escape, kelimeler)) + r")\b", re.I)

engel = kalip(ayar["engelli_kelimeler"])
turkiye = kalip(ayar["turkiye_kelimeleri"])
simdi = time.time()
sonuc = {"guncelleme": int(simdi), "kategoriler": {}, "sorunlu": []}

for ad, kat in ayar["kategoriler"].items():
    listeler = []
    for kaynak, adres in kat["kaynaklar"]:
        try:
            istek = Request(adres, headers={"User-Agent": "Mozilla/5.0 haber-okuyucu"})
            akis = feedparser.parse(urlopen(istek, timeout=30).read())
            if not akis.entries:
                raise ValueError("boş")
        except Exception as hata:
            print("SORUN:", kaynak, hata)
            sonuc["sorunlu"].append(kaynak)
            continue
        secilen = []
        for e in akis.entries:
            baslik = html.unescape(e.get("title", "")).strip()
            ozet = html.unescape(re.sub("<[^>]+>", " ", e.get("summary", "")))
            ozet = " ".join(ozet.split())[:240]
            if "news.google.com" in adres:
                ozet = ""
            tarih = e.get("published_parsed") or e.get("updated_parsed")
            an = calendar.timegm(tarih) if tarih else 0
            metin = baslik + " " + ozet
            if not baslik or engel.search(metin):
                continue
            if kat.get("sadece_turkiye") and not turkiye.search(metin):
                continue
            # Haberde 3 günden, diğer konularda 10 günden eskileri alma
            gun = 3 if kat.get("sadece_turkiye") else 10
            if an and simdi - an > gun * 86400:
                continue
            secilen.append({"baslik": baslik, "ozet": ozet, "link": e.get("link", ""), "kaynak": kaynak, "zaman": an})
        secilen.sort(key=lambda x: -x["zaman"])
        listeler.append(secilen)
    # Tek kaynak listeyi doldurmasın: sırayla her kaynaktan birer tane al
    karisik, gorulen = [], set()
    for sira in range(ayar["gunluk_sinir"]):
        for liste in listeler:
            if sira < len(liste) and liste[sira]["baslik"].lower() not in gorulen:
                gorulen.add(liste[sira]["baslik"].lower())
                karisik.append(liste[sira])
    sonuc["kategoriler"][ad] = karisik[:ayar["gunluk_sinir"]]

def cevir(metin):
    """Ücretsiz (resmi olmayan) Google çeviri adresi; hata olursa None döner."""
    if not metin:
        return ""
    adres = "https://translate.googleapis.com/translate_a/single?" + urlencode(
        {"client": "gtx", "sl": "auto", "tl": "tr", "dt": "t", "q": metin})
    try:
        istek = Request(adres, headers={"User-Agent": "Mozilla/5.0"})
        veri = json.load(urlopen(istek, timeout=20))
        return "".join(parca[0] for parca in veri[0] if parca[0])
    except Exception as hata:
        print("ÇEVİRİ SORUNU:", hata)
        return None

for liste in sonuc["kategoriler"].values():
    for h in liste:
        for alan in ("baslik", "ozet"):
            ceviri = cevir(h[alan])
            if ceviri is not None:
                h[alan + "_tr"] = ceviri
            time.sleep(0.3)

json.dump(sonuc, open("haberler.json", "w", encoding="utf-8"), ensure_ascii=False)
print({k: len(v) for k, v in sonuc["kategoriler"].items()})
