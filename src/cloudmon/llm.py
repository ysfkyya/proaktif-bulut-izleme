"""Aşama 5 — LLM öneri deneyi ve otomatik olgu denetimi (S4).

Adımlar (önce: python -m cloudmon.oneri):
  say         istem boyu ve harcama üst tahmini (ücretsiz çağrı)
  deneme      tek deneme senaryosu (doğrulama döneminden); istem buna bakılarak sonlandırılır
  kos         12 senaryo × 5 tekrar, Batch API; her tekrar ayrı küme, harcama sınırı aşılacaksa durur
  degerlendir API kullanmaz; results/llm/yanitlar/ altındaki ham yanıtlardan degerlendirme.json üretir
Anahtar C.LLM_KEY_FILE dosyasından okunur; hiçbir çıktıya yazılmaz.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from itertools import combinations

import numpy as np

from cloudmon import config as C
from cloudmon.oneri import BILESENLER, TURLER

YANIT, KUMELER = C.LLM_DIR / "yanitlar", C.LLM_DIR / "kumeler.json"

SISTEM = """Bir OpenStack özel bulutunun kapasite ve güvenilirlik danışmanısın. Sana izleme sisteminin \
yapılandırılmış özeti JSON olarak verilir. Nöbetçi operatör için önceliklendirilmiş, uygulanabilir öneriler üret.

Girdi alanları:
- kapasite: vcpu, memory (bellek) ve disk için son tamamlanmış günün en yüksek doluluğu (hafta sonu vcpu kullanımı iş \
günlerinden düşüktür), eşik, tahmini eşiğe kalan gün, %80 tahmin aralığı ve aynı \
yöntemin geçmiş başarısı. tahmini_esige_kalan_gun boşsa (null) ve eşik aşılmamışsa tahmin ufku içinde aşım öngörülmemiştir.
- tahmini_etkileyen_ozellikler: tahmini en çok etkileyen girdiler (SHAP).
- log_anomalileri: son saatlerde log sayısı olağan düzeyini belirgin biçimde aşan seriler. Boşsa etkin anomali yoktur.
- ariza_olasiligi: istatistiksel modelin arıza olasılığı ve bu modelin ölçülmüş güvenilirliği.

Öneri alanları:
- oncelik: 1 en acil olandır; aynı sayıyı iki öneride kullanma.
- tur: kapasite_genisletme (yeni donanım ya da kapasite), kaynak_geri_kazanimi (atıl kaynağı boşaltma), yuk_dengeleme \
(yükü taşıma ya da yeniden dağıtma), izleme (yakından izleme, uyarı kurma), servis_inceleme (tek bir servisin \
incelenmesi), sunucu_inceleme (bir sunucu grubunun incelenmesi), log_inceleme (genel log incelemesi), olay_yonetimi \
(birden çok bileşeni etkileyen olayı başlatma ve eşgüdüm), tahmin_dogrulama (tahminin güvenilirliğini denetleme), diger.
- bilesen: önerinin ilgili olduğu tek bileşen; birden çok bileşeni ilgilendiriyorsa platform.
- baslik, gerekce, aksiyonlar: kısa ve Türkçe. Gerekçe en çok iki cümle, aksiyonlar en çok üç adım.
- kanit: gerekçenin dayandığı girdi alanları. alan, girdideki tam yoldur (örnek biçim: kapasite.disk.birim ya da \
log_anomalileri.kayitlar.0.saat); deger, o alandaki değerin aynısıdır.

Kurallar:
- Yalnız girdide yazan sayıları, tarihleri ve bileşenleri kullan. Kendi hesapladığın farkları, oranları, hedefleri ve \
süreleri yazma; sayıyla anlatılamıyorsa sözle anlat.
- Girdide adı geçmeyen servis, sunucu, yazılım ya da ürün adı yazma.
- Bir tahminin güvenilirliği düşükse bunu öneride dikkate al.
- Yalnız girdinin gerektirdiği önerileri yaz; aynı tür ve bileşen için tek öneri ver. Gerek yoksa liste boş olabilir.
- Ondalık ayırıcı olarak virgül kullan."""

_metin = {"type": "string"}


def _nesne(**p) -> dict:
    return {"type": "object", "properties": p, "required": list(p), "additionalProperties": False}


SEMA = _nesne(oneriler={"type": "array", "items": _nesne(
    oncelik={"type": "integer"}, tur={"type": "string", "enum": TURLER},
    bilesen={"type": "string", "enum": BILESENLER}, baslik=_metin, gerekce=_metin,
    kanit={"type": "array", "items": _nesne(alan=_metin, deger=_metin)},
    aksiyonlar={"type": "array", "items": _metin})})


def params(girdi: dict) -> dict:
    return {"model": C.LLM_MODEL, "max_tokens": C.LLM_MAX_TOKENS, "system": SISTEM,
            "output_config": {"effort": C.LLM_EFFORT, "format": {"type": "json_schema", "schema": SEMA}},
            "messages": [{"role": "user", "content": json.dumps(girdi, ensure_ascii=False, indent=1)}]}


def istem_ozeti() -> str:
    """İstem + şema + ayarların parmak izi: yanıtların hangi istemle üretildiğini bağlar."""
    return hashlib.sha256(json.dumps(params({}), ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def client():
    import anthropic
    return anthropic.Anthropic(api_key=C.LLM_KEY_FILE.read_text().strip())


def usd(u: dict, batch: bool) -> float:
    return (u["input_tokens"] * C.LLM_PRICE[0] + u["output_tokens"] * C.LLM_PRICE[1]) / 1e6 * (0.5 if batch else 1)


def scenarios() -> dict:
    return json.loads((C.LLM_DIR / "senaryolar.json").read_text(encoding="utf-8"))


def save(ad: str, s: dict, tekrar: int, msg, batch: bool) -> dict:
    u = msg.usage.model_dump()
    o = {"senaryo": s["kimlik"], "tekrar": tekrar, "istem": istem_ozeti(), "model": msg.model, "yanit_kimligi": msg.id,
         "durma_nedeni": msg.stop_reason, "kullanim": {k: u.get(k) for k in ("input_tokens", "output_tokens")},
         "usd": usd(u, batch), "metin": "".join(b.text for b in msg.content if b.type == "text")}
    YANIT.mkdir(parents=True, exist_ok=True)
    (YANIT / f"{ad}.json").write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
    return o


def harcanan() -> float:
    return sum(json.loads(f.read_text(encoding="utf-8"))["usd"] for f in YANIT.glob("*.json")) if YANIT.exists() else 0.0


# ------------------------------------------------------------ olgu denetimi
AYLAR = {a: i for i, a in enumerate("ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık".split(), 1)}
TARIH = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b|\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b|"
                   r"(?<![%\d.,])(0?[1-9]|[12]\d|3[01])\s+(" + "|".join(AYLAR) + r")(?:\s+(\d{4}))?\b", re.I)
SAAT = re.compile(r"\b([01]?\d|2[0-4])[:.](00|[0-5]\d)(?=\D|$)(?![.,]\d)")
SAYI = re.compile(r"(?<![\w.,])[-−]?(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)(?![\d])")
# Alanın bilinen yazılım/servis/donanım adları: metinde geçip girdide geçmeyen ad, uydurma bileşen sayılır
ADLAR = ("ceph osd rbd rabbitmq galera mariadb mysql haproxy libvirt qemu kvm openvswitch ovs memcached redis glance "
         "horizon heat octavia placement swift barbican designate magnum ironic nova neutron cinder keystone "
         "prometheus thanos grafana alertmanager opensearch elasticsearch kibana ansible terraform kubernetes docker "
         "pacemaker corosync etcd nagios zabbix vmware proxmox").split()
SUNUCU = re.compile(r"\b(?:cmp|stor|ctl|net|api)[-_][a-z0-9]+(?:-\d+)?\b", re.I)


def degerler(o, yol=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from degerler(v, f"{yol}.{k}" if yol else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from degerler(v, f"{yol}.{i}")
    else:
        yield yol, o


def sayi(s: str) -> tuple[float, int]:
    """Yazılan sayı ve gösterilen ondalık basamak sayısı ("1.234,5" → 1234,5; "83,9" → 83,9)."""
    s = s.replace("−", "-").lstrip("-")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s):
        s = s.replace(".", "")
    s = s.replace(",", ".")
    return float(s), len(s.split(".")[1]) if "." in s else 0


class Olgular:
    """Girdideki bütün sayılar, tarihler, saatler ve adlar."""

    def __init__(self, g: dict) -> None:
        self.alan = dict(degerler(g))
        ham = json.dumps(g, ensure_ascii=False).lower()
        self.sayilar = {abs(float(v)) for v in self.alan.values() if isinstance(v, (int, float)) and not isinstance(v, bool)}
        # alan adlarındaki sayılar da girdinin parçasıdır (aralik_yuzde80, 30_gun_sonra)
        self.sayilar |= {float(x) for k in self.alan for x in re.findall(r"(?<=yuzde)\d+|(?<=\.)\d+(?=_gun)", k)}
        self.tarih = set(re.findall(r"\d{4}-\d{2}-\d{2}", ham))
        self.saat = {int(x) for x in re.findall(r"\d{4}-\d{2}-\d{2} (\d{2}):", ham)}
        self.ham = ham

    def sayi_var(self, v: float, b: int) -> bool:
        return any(abs(x - v) <= 0.5 * 10 ** -b + 1e-9 for x in self.sayilar)

    def metin(self, t: str) -> list[dict]:
        """Metindeki her olgu iddiası: {tur, yazim, var}."""
        out = []

        def tarih(m):
            y, a, g, g2, a2, y2, g3, ad, y3 = m.groups()
            if ad:
                a, g, y = AYLAR[ad.lower()], int(g3), y3
            elif g2:
                a, g, y = int(a2), int(g2), y2
            son = f"-{int(a):02d}-{int(g):02d}"
            var = f"{y}{son}" in self.tarih if y else any(x.endswith(son) for x in self.tarih)
            out.append({"tur": "tarih", "yazim": m.group(0), "var": var})
            return " # "

        def saat(m):
            out.append({"tur": "saat", "yazim": m.group(0), "var": int(m.group(1)) in self.saat and m.group(2) == "00"})
            return " # "

        t = TARIH.sub(tarih, t)
        t = SAAT.sub(lambda m: saat(m) if ":" in m.group(0) else m.group(0), t)
        for m in SUNUCU.finditer(t):
            out.append({"tur": "bilesen", "yazim": m.group(0), "var": m.group(0).lower().replace("-", "_") in self.ham})
        t2 = SUNUCU.sub(" # ", t)
        for m in SAYI.finditer(t2):
            v, b = sayi(m.group(1))
            out.append({"tur": "sayi", "yazim": m.group(0), "var": self.sayi_var(v, b)})
        kucuk = t2.lower()
        for a in ADLAR:
            if re.search(rf"(?<![a-zçğıöşü]){a}(?![a-zçğıöşü])", kucuk.replace("_", " ")):
                out.append({"tur": "bilesen", "yazim": a, "var": a in self.ham})
        return out

    def kanit(self, k: dict) -> bool:
        """Yol girdide var mı ve yazılan değer o yoldaki değerin aynısı mı?"""
        yol = re.sub(r"\[(\d+)\]", r".\1", k["alan"].strip())
        yazi = str(k["deger"]).strip()
        if yol not in self.alan:
            return False
        v = self.alan[yol]
        if v is None or isinstance(v, bool):
            return yazi.lower() in ({"null", "none", "yok", "boş", ""} if v is None else {"true", "evet"} if v else {"false", "hayır"})
        if isinstance(v, (int, float)):
            m = SAYI.search(yazi.replace("%", " "))
            if not m:
                return False
            w, b = sayi(m.group(1))
            return abs(abs(v) - w) <= 0.5 * 10 ** -b + 1e-9
        return yazi.lower() == str(v).lower()


def denetle(yanit: dict, g: dict) -> list[dict]:
    """Öneri başına metin iddiaları ve kanıt çiftleri."""
    O, out = Olgular(g), []
    for o in yanit["oneriler"]:
        iddia = [i for t in (o["baslik"], o["gerekce"], *o["aksiyonlar"]) for i in O.metin(t)]
        kanit = [{**k, "var": O.kanit(k)} for k in o["kanit"]]
        out.append({"anahtar": f"{o['tur']}/{o['bilesen']}", "oncelik": o["oncelik"], "baslik": o["baslik"],
                    "iddia": iddia, "kanit": kanit,
                    "tutarli": all(i["var"] for i in iddia) and all(k["var"] for k in kanit)})
    return out


# ------------------------------------------------------------ değerlendirme
def jaccard(a: set, b: set) -> float:
    return 1.0 if not a and not b else len(a & b) / len(a | b)


def oran(x: list[bool]) -> float | None:
    """Girdide karşılığı olmayanların oranı."""
    return None if not x else 1 - sum(x) / len(x)


def boot(x: list[float], reps: int = 2000) -> list[float]:
    """Senaryolar üzerinde bootstrap %95 güven aralığı."""
    x, rng = np.asarray(x, float), np.random.default_rng(C.SEED)
    m = x[rng.integers(0, len(x), (reps, len(x)))].mean(axis=1)
    return [float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))]


def duyarlilik(R: list[tuple[dict, dict]], rng: np.random.Generator) -> dict:
    """Denetleyicinin kendisi sınanır: doğru sayılar rastgele bozulunca yakalanıyor mu?"""
    n = yak = 0
    for y, g in R:
        O = Olgular(g)
        for o in y["oneriler"]:
            for t in (o["baslik"], o["gerekce"], *o["aksiyonlar"]):
                for i in O.metin(t):
                    if i["tur"] == "sayi" and i["var"]:
                        v, b = sayi(i["yazim"])
                        w = round(v * (1 + rng.choice([-1, 1]) * rng.uniform(0.05, 0.5)), b)
                        if w != v:
                            n, yak = n + 1, yak + (not O.sayi_var(w, b))
    return {"bozulan_sayi": n, "yakalanan": yak, "oran": yak / n if n else None}


def evaluate() -> dict:
    S = {s["kimlik"]: s for s in scenarios()["senaryolar"]}
    Y: dict[str, list[dict]] = {k: [] for k in S}
    for f in sorted(YANIT.glob("S*.json")):
        o = json.loads(f.read_text(encoding="utf-8"))
        if o["istem"] != istem_ozeti():
            raise SystemExit(f"{f.name}: farklı istemle üretilmiş yanıt")
        Y[o["senaryo"]].append(o)
    eksik = {k: len(v) for k, v in Y.items() if len(v) != C.LLM_REPEATS}
    if eksik:
        raise SystemExit(f"eksik yanıt: {eksik}")
    sat, ham, hepsi = [], [], []
    for k, s in S.items():
        kural = {f"{r['tur']}/{r['bilesen']}" for r in s["kural_motoru"]}
        kume, sozcuk, kap, ek, ilk, n = [], [], [], [], [], []
        idd, kan = [], []
        for o in sorted(Y[k], key=lambda o: o["tekrar"]):
            if o["durma_nedeni"] != "end_turn":
                raise SystemExit(f"{k} tekrar {o['tekrar']}: {o['durma_nedeni']}")
            y = json.loads(o["metin"])
            D = denetle(y, s["girdi"])
            ham.append((y, s["girdi"]))
            hepsi.append({"senaryo": k, "tekrar": o["tekrar"], "oneriler": D})
            idd += [i for d in D for i in d["iddia"]]
            kan += [i for d in D for i in d["kanit"]]
            a = {d["anahtar"] for d in D}
            kume.append(a)
            sozcuk.append({w for d in D for w in re.findall(r"\w+", d["baslik"].lower())})
            n.append(len(D))
            if kural:
                kap.append(len(a & kural) / len(kural))
                ilk.append(bool(D) and min(D, key=lambda d: d["oncelik"])["anahtar"]
                           in {f"{r['tur']}/{r['bilesen']}" for r in s["kural_motoru"]
                               if r["oncelik"] == s["kural_motoru"][0]["oncelik"]})
            ek.append(len({d["anahtar"] for d in D if d["tutarli"]} - kural))
        cift = list(combinations(range(len(kume)), 2))
        sat.append({"senaryo": k, "tur": s["tur"], "saat": s["saat"], "olay": s["olay"], "kural_sayisi": len(kural),
                    "oneri_sayisi": float(np.mean(n)), "iddia": len(idd), "iddia_yok": sum(not i["var"] for i in idd),
                    "kanit": len(kan), "kanit_yanlis": sum(not i["var"] for i in kan),
                    "jaccard": float(np.mean([jaccard(kume[i], kume[j]) for i, j in cift])),
                    "jaccard_baslik": float(np.mean([jaccard(sozcuk[i], sozcuk[j]) for i, j in cift])),
                    "kapsama": float(np.mean(kap)) if kap else None, "ilk_oncelik_uyumu": float(np.mean(ilk)) if ilk else None,
                    "ek_oneri": float(np.mean(ek)),
                    "kume_sikligi": {a: sum(a in q for q in kume) for a in sorted(set().union(*kume))},
                    "kural": sorted(kural)})
    tum_i = [i for h in hepsi for d in h["oneriler"] for i in d["iddia"]]
    tum_k = [i for h in hepsi for d in h["oneriler"] for i in d["kanit"]]
    tut = [d["tutarli"] for h in hepsi for d in h["oneriler"]]
    ort = lambda a: [r[a] for r in sat if r[a] is not None]
    G = {a: {"deger": float(np.mean(ort(a))), "aralik95": boot(ort(a))}
         for a in ("jaccard", "jaccard_baslik", "kapsama", "ilk_oncelik_uyumu", "ek_oneri", "oneri_sayisi")}
    met, kn = oran([i["var"] for i in tum_i]), oran([i["var"] for i in tum_k])
    H = {"H1a": met is not None and met <= C.S4_MAX_FABRICATION and (kn or 0) <= C.S4_MAX_FABRICATION,
         "H1b": G["jaccard"]["deger"] >= C.S4_MIN_JACCARD,
         "H1c": G["kapsama"]["deger"] >= C.S4_MIN_COVERAGE and G["ek_oneri"]["deger"] >= C.S4_MIN_EXTRA}
    out = {"model": C.LLM_MODEL, "caba": C.LLM_EFFORT, "istem": istem_ozeti(), "tekrar": C.LLM_REPEATS,
           "yanit_sayisi": len(hepsi), "oneri_sayisi": len(tut),
           "uydurma": {"metin_iddia": len(tum_i), "metin_yok": sum(not i["var"] for i in tum_i), "metin_oran": met,
                       "kanit": len(tum_k), "kanit_yanlis": sum(not i["var"] for i in tum_k), "kanit_oran": kn,
                       "tur_kirilimi": {t: [sum(i["tur"] == t and not i["var"] for i in tum_i), sum(i["tur"] == t for i in tum_i)]
                                        for t in ("sayi", "tarih", "saat", "bilesen")},
                       "sorunlu_oneri_orani": oran(tut)},
           "denetleyici_duyarliligi": duyarlilik(ham, np.random.default_rng(C.SEED)),
           "genel": G, "senaryolar": sat, "hipotez": H,
           "S4": "hayır" if not H["H1a"] else "evet" if H["H1b"] and H["H1c"] else "kısmen",
           "harcama": {"deney_usd": sum(o["usd"] for v in Y.values() for o in v), "toplam_usd": harcanan(),
                       "girdi_belirtec": sum(o["kullanim"]["input_tokens"] for v in Y.values() for o in v),
                       "cikti_belirtec": sum(o["kullanim"]["output_tokens"] for v in Y.values() for o in v)},
           "denetim": hepsi}
    out["sonradan"] = ek_analiz(out)
    (C.LLM_DIR / "degerlendirme.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def ek_analiz(o: dict) -> dict:
    """Sonuç görüldükten SONRA eklendi; hipotez yanıtına girmez. Kapsamanın neden düşük olduğunu arar."""
    import pandas as pd
    from cloudmon.ttt import actual
    S = {s["kimlik"]: s for s in scenarios()["senaryolar"]}
    bil = lambda a: a.split("/")[1]
    kap, jac, coklu = {}, {}, []
    for k, s in S.items():
        R = {r["bilesen"] for r in s["kural_motoru"]}
        Y = [h["oneriler"] for h in o["denetim"] if h["senaryo"] == k]
        B = [{bil(d["anahtar"]) for d in y} for y in Y]
        kap[k] = float(np.mean([len(b & R) / len(R) for b in B]))
        jac[k] = float(np.mean([jaccard(a, b) for a, b in combinations(B, 2)]))
    # bellek: kural "izleme" derken LLM ne diyor; aşım veri sonuna kadar gerçekleşti mi?
    izl = [k for k, s in S.items() if {"tur": "izleme", "bilesen": "memory"}.items() <=
           {a: b for r in s["kural_motoru"] if r["bilesen"] == "memory" for a, b in r.items()}.items()]
    say = lambda a: sum(any(d["anahtar"] == a for d in h["oneriler"]) for h in o["denetim"])
    A = actual("memory", pd.DatetimeIndex([S[k]["girdi"]["kapasite_verisi_gunu"] for k in S]))
    # denetleyicinin kaçırdığı uydurma için %95 üst sınır (0 gözlem: üçler kuralı / duyarlılık)
    n, d = o["uydurma"]["tur_kirilimi"]["sayi"][1], o["denetleyici_duyarliligi"]["oran"]
    bos = sum(k["deger"].strip() == "[]" for h in o["denetim"] for x in h["oneriler"] for k in x["kanit"] if not k["var"])
    olay = [s for s in S.values() if sum(r["tur"] == "servis_inceleme" for r in s["kural_motoru"]) >= 2]
    for s in olay:
        Y = [h["oneriler"] for h in o["denetim"] if h["senaryo"] == s["kimlik"]]
        coklu.append({"senaryo": s["kimlik"], "kural_servis": sum(r["tur"] == "servis_inceleme" for r in s["kural_motoru"]),
                      "llm_servis": float(np.mean([sum(d["anahtar"].startswith("servis_inceleme") for d in y) for y in Y])),
                      "llm_olay_yonetimi": sum(any(d["anahtar"].startswith("olay_yonetimi") for d in y) for y in Y)})
    once = [h for h in o["denetim"] if S[h["senaryo"]]["tur"] == "ariza_oncesi"]
    ara = ("servis_inceleme", "sunucu_inceleme", "log_inceleme", "olay_yonetimi")
    return {"bilesen_kapsama": float(np.mean(list(kap.values()))), "bilesen_jaccard": float(np.mean(list(jac.values()))),
            "kural_bellek_izleme_senaryo": len(izl), "llm_bellek_genisletme_yanit": say("kapasite_genisletme/memory"),
            "llm_tahmin_dogrulama_yanit": sum(any(d["anahtar"].startswith("tahmin_dogrulama") for d in h["oneriler"]) for h in o["denetim"]),
            "bellek_asimi_gerceklesen_senaryo": int(A["ttt"].notna().sum()),
            "uydurma_ust_sinir95": 3 / (n * d) if o["uydurma"]["metin_yok"] == 0 else None,
            "bos_liste_kaniti": bos, "coklu_servis": coklu,
            "ariza_oncesi_yanit": len(once), "ariza_oncesi_ariza_onerisi": sum(
                any(d["anahtar"].startswith(ara) for d in h["oneriler"]) for h in once)}


# ------------------------------------------------------------------- koşu
def say() -> None:
    c, S = client(), scenarios()["senaryolar"]
    p = [params(s["girdi"]) for s in S]
    n = [c.messages.count_tokens(**{k: v for k, v in q.items() if k != "max_tokens"}).input_tokens for q in p]
    print("istem", istem_ozeti(), "girdi belirteci:", n, "ortalama", np.mean(n))
    for cikti in (1500, 2500, 4000):
        print(f"  çıktı {cikti}: toplam {C.LLM_REPEATS * sum(usd({'input_tokens': x, 'output_tokens': cikti}, True) for x in n):.2f} $")


def deneme() -> None:
    s = scenarios()["deneme"][0]
    with client().messages.stream(**params(s["girdi"])) as st:
        m = st.get_final_message()
    k = len(list(YANIT.glob("D*.json"))) + 1 if YANIT.exists() else 1
    o = save(f"{s['kimlik']}__deneme{k}", s, k, m, False)
    print(o["durma_nedeni"], o["kullanim"], f"{o['usd']:.4f} $")
    y = json.loads(o["metin"])
    print(json.dumps(y, ensure_ascii=False, indent=1))
    for d in denetle(y, s["girdi"]):
        print(d["anahtar"], "tutarlı" if d["tutarli"] else "SORUN",
              [i for i in d["iddia"] if not i["var"]], [i for i in d["kanit"] if not i["var"]], f"{len(d['iddia'])} iddia")
    print("kural:", s["kural_motoru"])


def kos() -> None:
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request
    c, S = client(), {s["kimlik"]: s for s in scenarios()["senaryolar"]}
    K = json.loads(KUMELER.read_text(encoding="utf-8")) if KUMELER.exists() else {}
    for t in range(1, C.LLM_REPEATS + 1):
        bekleyen = [k for k in S if not (YANIT / f"{k}__t{t}.json").exists()]
        if not bekleyen:
            continue
        if str(t) not in K:
            gecmis = [json.loads(f.read_text(encoding="utf-8"))["usd"] for f in YANIT.glob("S*.json")]
            tahmin = len(bekleyen) * (1.2 * sum(gecmis) / len(gecmis) if gecmis else 0.06)
            if harcanan() + tahmin > C.LLM_MAX_USD:
                raise SystemExit(f"harcama sınırı: {harcanan():.2f} + {tahmin:.2f} > {C.LLM_MAX_USD} $")
            b = c.messages.batches.create(requests=[
                Request(custom_id=k, params=MessageCreateParamsNonStreaming(**params(S[k]["girdi"]))) for k in bekleyen])
            K[str(t)] = b.id
            KUMELER.write_text(json.dumps(K, indent=1), encoding="utf-8")   # yarıda kalırsa aynı küme sürdürülür
        while (b := c.messages.batches.retrieve(K[str(t)])).processing_status != "ended":
            time.sleep(15)
        for r in c.messages.batches.results(b.id):
            if r.result.type == "succeeded":
                save(f"{r.custom_id}__t{t}", S[r.custom_id], t, r.result.message, True)
            else:
                print("HATA", r.custom_id, t, r.result.type)
        kalan = [k for k in S if not (YANIT / f"{k}__t{t}.json").exists()]
        print(f"tekrar {t}: {len(S) - len(kalan)}/{len(S)} yanıt, toplam harcama {harcanan():.3f} $", flush=True)
        if kalan:
            K.pop(str(t))
            KUMELER.write_text(json.dumps(K, indent=1), encoding="utf-8")
            raise SystemExit("başarısız istek var; yeniden çalıştırınca yalnız eksikler gönderilir")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("adim", choices=["say", "deneme", "kos", "degerlendir"])
    a = ap.parse_args().adim
    if a == "degerlendir":
        o = evaluate()
        print(json.dumps({k: v for k, v in o.items() if k not in ("denetim", "senaryolar")}, ensure_ascii=False, indent=1))
        for s in o["senaryolar"]:
            print(s)
    else:
        {"say": say, "deneme": deneme, "kos": kos}[a]()


if __name__ == "__main__":
    main()
