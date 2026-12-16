"""SENTETİK bulut izleme verisi üreteci. Çıktılar gerçek bir ortamdan ALINMAMIŞTIR.

Kullanım: python uret.py            (tek tohum: TOHUM; aynı tohum aynı dosyaları verir)
Tasarım gerekçeleri ../README.md içindedir. Parametreler model sonucu görülmeden sabitlenmiştir.
Log ileti kalıpları: sablonlar.py (OpenStack projelerinin ileti biçimleri örnek alınmıştır).
"""
import csv
import gzip
import io
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

from sablonlar import PROG_GROUP, TEMPLATES

TOHUM = 20261216
CIKTI = Path(__file__).resolve().parents[1]
BAS, GUN = datetime(2025, 1, 1), 546
SAAT = GUN * 24
ESIK = {"vcpu": 85.0, "memory": 80.0, "disk": 75.0}

# ---- kapasite tasarımı
GECIKME_GUN = 14                      # talep önce loglara, bu kadar gün sonra kullanıma yansır
REJIM_GUN = (25, 70)                  # bir büyüme rejiminin süresi
BUYUME = {"vcpu": (0.03, 0.42), "memory": (0.03, 0.42), "disk": (0.03, 0.30)}   # yüzde puan/gün
ILK = {"vcpu": 66.0, "memory": 62.0, "disk": 60.0}
HEDEF = {"vcpu": 70.0, "memory": 66.0, "disk": 62.0}      # genişletme sonrası doluluk
TEDARIK_GUN = (20, 40)
GUNLUK_GENLIK = {"vcpu": 2.2, "memory": 0.9, "disk": 0.15}
GURULTU = {"vcpu": 0.45, "memory": 0.25, "disk": 0.10}
# ---- arıza tasarımı
N_ARIZA, N_YANLIS, ONCUL_OLASILIK = 180, 60, 0.75
ONCUL_SAAT = (8, 30)
TUR = {  # olay türü: (kind, şablon etiketi, ağırlık, servisler, kök nedenler, yapılan işlemler)
    "rabbitmq_partition": ("incident", "rabbit", 22, "rabbitmq, nova, neutron, cinder",
        ["network partition between controller nodes", "memory high watermark reached on one broker"],
        ["Bölünen düğüm kümeye yeniden katıldı", "Bekleyen kuyruklar temizlendi"]),
    "galera_pool_exhaustion": ("incident", "galera", 22, "galera, nova-api, neutron-server, keystone",
        ["DB connection pool exhausted by long-running queries", "flow control pause on one galera node"],
        ["Uzun süren sorgular sonlandırıldı", "Bağlantı havuzu sınırı artırıldı"]),
    "neutron_ovs_agent_failure": ("incident", "ovs", 24, "neutron-openvswitch-agent, nova-compute",
        ["openvswitch agent lost connection to ovsdb", "flow table resync loop after agent restart"],
        ["Ajan yeniden başlatıldı", "Akış tabloları eşitlendi"]),
    "libvirt_hang": ("degradation", "libvirt", 24, "nova-compute",
        ["libvirtd blocked on domain job lock", "qemu monitor not responding"],
        ["libvirtd yeniden başlatıldı", "Takılan sanal makineler taşındı"]),
    "ceph_slow_ops": ("incident", "ceph", 28, "ceph, cinder-volume, nova-compute (rbd)",
        ["failing SSD with high commit latency", "OSD flapping after heartbeat loss"],
        ["Arızalı OSD kümeden çıkarıldı", "Disk değiştirildi"]),
    "keystone_cache_failure": ("incident", "memcache", 18, "keystone, all API services",
        ["memcached connection limit reached", "memcached node evicting tokens"],
        ["memcached yeniden başlatıldı", "Bağlantı sınırı artırıldı"]),
    "compute_host_failure": ("incident", "hostdown", 22, "nova-compute",
        ["DIMM uncorrectable ECC error", "PSU failure", "kernel panic in NIC driver"],
        ["Sanal makineler başka sunuculara tahliye edildi", "Arızalı donanım değiştirildi"]),
    "l3_ha_failover": ("incident", "l3", 20, "neutron-l3-agent",
        ["keepalived VRRP flapping on network node", "namespace cleanup stalled"],
        ["Yönlendiriciler yedek düğüme alındı", "Ağ düğümü yeniden başlatıldı"]),
}
TATIL = {(1, 1), (4, 23), (5, 1), (5, 19), (7, 15), (8, 30), (10, 29)}

R = np.random.default_rng(TOHUM)
zt = lambda h: BAS + timedelta(hours=float(h))
fs = lambda d: d.strftime("%Y-%m-%d %H:%M:%S")
HEXD = np.array(list("0123456789abcdef"))


class Hex:
    """Hızlı rastgele onaltılık metin."""
    def __init__(self): self.b, self.i = "", 0

    def al(self, n):
        if self.i + n > len(self.b):
            self.b, self.i = "".join(HEXD[R.integers(0, 16, 1 << 20)]), 0
        s = self.b[self.i:self.i + n]; self.i += n
        return s


H = Hex()
uid = lambda: "-".join((H.al(8), H.al(4), H.al(4), H.al(4), H.al(12)))
sec = lambda L: L[int(R.random() * len(L))]
tam = lambda a, b: int(R.integers(a, b + 1))


def ar1(n, fi, sd):
    e, x = R.normal(0, sd * np.sqrt(1 - fi ** 2), n), np.zeros(n)
    for i in range(1, n):
        x[i] = fi * x[i - 1] + e[i]
    return x


# ================================================================ takvim
gunler = [BAS + timedelta(days=i) for i in range(GUN)]
is_gunu = np.array([d.weekday() < 5 and (d.month, d.day) not in TATIL for d in gunler], float)
saat = np.arange(SAAT) % 24
isg = np.repeat(is_gunu, 24)
gunluk = np.exp(-((saat - 14) / 4.2) ** 2)                      # 14:00 çevresinde iş saati zirvesi
yuk = 0.35 + (0.25 + 0.75 * isg) * gunluk                       # 0,35–1,35 arası genel yük


# ================================================================ kapasite
def rejimler(a, b):
    """Günlük talep (yüzde puan/gün) ve log sinyali için standartlaştırılmış hâli."""
    g, n = [], GUN + GECIKME_GUN
    dusuk = bool(R.integers(2))
    while len(g) < n:
        orta = (a + b) / 2
        v = R.uniform(a, orta - 0.05 * (b - a)) if dusuk else R.uniform(orta + 0.05 * (b - a), b)
        g += [v] * tam(*REJIM_GUN); dusuk = not dusuk
    g = np.convolve(np.pad(g[:n], 2, "edge"), np.ones(5) / 5, "valid")
    return g, (g - (a + b) / 2) / ((b - a) / 2)


talep = {r: rejimler(*BUYUME[r]) for r in ESIK}
kap = {"vcpu": np.full(SAAT, 3072.0), "memory": np.full(SAAT, 24576.0), "disk": np.full(SAAT, 420.0)}
kul = {r: np.zeros(SAAT) for r in ESIK}
KULKAP0 = {r: kap[r][0] for r in ESIK}
degisim, plan = [], []

for r in ESIK:
    g, sv = talep[r][0][:GUN], ILK[r] / 100 * KULKAP0[r]        # kullanım talebi GECIKME_GUN geriden izler
    gur = ar1(SAAT, 0.97, GURULTU[r])
    sicr = np.zeros(GUN)
    for d in R.choice(np.arange(30, GUN - 5), 6, replace=False):  # önceden planlanan büyük proje taşımaları
        sicr[d] = R.uniform(0.4, 1.2)
        miktar = sicr[d] / 100 * kap[r][0]
        plan.append([int(d) - tam(10, 25), int(d), "proje_tasima", r, round(miktar, 1), "Yeni proje taşıması"])
    bekleyen, son7 = None, []
    for d in range(GUN):
        s = slice(24 * d, 24 * d + 24)
        C0 = kap[r][24 * d]
        sv += (g[d] + R.normal(0, 0.03) + sicr[d]) / 100 * C0
        hafta = (0.25 + 0.75 * is_gunu[d]) * gunluk[:24]
        kul[r][s] = sv + (GUNLUK_GENLIK[r] * hafta + gur[s]) / 100 * C0
        son7 = (son7 + [(100 * kul[r][s][10:] / kap[r][s][10:]).max()])[-7:]   # genişletme 10:00'da devreye girer
        if bekleyen is None and len(son7) == 7 and max(son7) >= ESIK[r] + 0.5 and d < GUN - 2:
            t = d + tam(*TEDARIK_GUN)
            bekleyen = (t, d)
            ad = {"vcpu": "capacity_order", "memory": "capacity_order", "disk": "storage_order"}[r]
            mt = {"vcpu": f"Purchase order for CPU-optimised compute nodes (7-day peak vCPU allocation {max(son7):.1f}%)",
                  "memory": f"Purchase order for memory-optimised compute nodes (7-day peak RAM allocation {max(son7):.1f}%)",
                  "disk": f"Ceph expansion ordered (cluster at {100 * kul[r][24 * d + 23] / C0:.1f}%)"}[r]
            degisim.append([24 * d + 23.5, 24 * d + 23.6, ad, "ceph" if r == "disk" else "nova", mt])
        if bekleyen and d + 1 == bekleyen[0] and d + 1 < GUN:
            birim = {"vcpu": 128.0, "memory": 1536.0, "disk": 20.0}[r]
            yeni = np.ceil(sv / (HEDEF[r] / 100) / birim) * birim
            h0 = 24 * (d + 1) + 10
            kap[r][24 * (d + 1):] = C0; kap[r][h0:] = max(yeni, C0 + birim)
            n = int((kap[r][h0] - C0) / birim)
            degisim.append([h0, h0 + 6, "storage_expansion" if r == "disk" else "compute_expansion",
                            "ceph" if r == "disk" else "nova, neutron", f"{n} units added for {r} (+{kap[r][h0] - C0:.0f})"])
            plan.append([bekleyen[1], d + 1, "donanim_ekleme", r, kap[r][h0] - C0, "Sipariş edilen kapasitenin devreye alınması"])
            bekleyen, son7 = None, []                            # eski kapasiteye göre yüzdeler yeni siparişi tetiklemesin
yuzde = {r: 100 * kul[r] / kap[r] for r in ESIK}
assert max(y.max() for y in yuzde.values()) < 100

# ================================================================ olaylar
W = np.array([v[2] for v in TUR.values()], float); W /= W.sum()
bakim = []
for ay in sorted({(d.year, d.month) for d in gunler}):
    c = [d for d in gunler if (d.year, d.month) == ay and d.weekday() == 5][1]
    bakim.append((c - BAS).days * 24 + 23)


def yerlestir(n, dolu, ara):
    out = []
    while len(out) < n:
        h = R.uniform(10 * 24, SAAT - 30)
        if all(abs(h - x) > ara for x in dolu) and all(not (b - 12 < h < b + 12) for b in bakim):
            out.append(h); dolu.append(h)
    return sorted(out)


dolu = []
arizalar, yanlis = [], []
for h in yerlestir(N_ARIZA, dolu, 38):
    tur = list(TUR)[R.choice(len(TUR), p=W)]
    onc = R.uniform(*ONCUL_SAAT) if R.random() < ONCUL_OLASILIK else None
    sure = float(np.clip(R.lognormal(np.log(2.6), 0.55), 0.6, 12))
    arizalar.append(dict(h=h, tur=tur, onc=onc, sure=sure, siddet=R.uniform(0.5, 1.5), host=None))
for h in yerlestir(N_YANLIS, dolu, 14):                          # kendiliğinden düzelen belirtiler
    yanlis.append(dict(h=h, tur=list(TUR)[R.choice(len(TUR), p=W)], onc=R.uniform(4, 16), siddet=R.uniform(0.3, 0.9)))

# ================================================================ log yoğunlukları (satır/saat)
ETIKET = defaultdict(list)
for i, t in enumerate(TEMPLATES):
    for e in t[7]:
        ETIKET[e].append(i)
uyari = lambda e: [i for i in ETIKET[e] if TEMPLATES[i][1] == "WARNING"]
kategori = lambda k, e="gen": [i for i in ETIKET[e] if TEMPLATES[i][0] == k]
TALEP_SABLON = {"vcpu": uyari("nvh"), "memory": kategori("memory_pressure"), "disk": uyari("cephfull") + uyari("backup")}
KOTA = uyari("quota")
kul_disi = {i for L in TALEP_SABLON.values() for i in L} | set(KOTA)
ORAN = np.zeros((SAAT, len(TEMPLATES)))


def ekle(idx, deger, dilim=slice(None)):
    w = R.dirichlet(np.full(len(idx), 2.0))
    for i, a in zip(idx, w):
        ORAN[dilim, i] += a * deger


gen = [i for i in ETIKET["gen"] if i not in kul_disi]
ag = np.array([(1.0 if TEMPLATES[i][1] == "WARNING" else 0.22) * R.lognormal(0, 0.5) for i in gen]); ag /= ag.sum()
taban = 17.0 * yuk * np.exp(ar1(SAAT, 0.9, 0.15))
for i, a in zip(gen, ag):
    ORAN[:, i] += a * taban
for r, L in TALEP_SABLON.items():                                # talep → log (kullanımdan GECIKME_GUN önce)
    z = np.repeat(talep[r][1][GECIKME_GUN:GECIKME_GUN + GUN], 24)
    ekle(L, 1.6 * np.exp(0.9 * z + np.repeat(ar1(GUN, 0.3, 0.15), 24)) * (0.6 + 0.6 * yuk))
zort = np.repeat(np.mean([talep[r][1][GECIKME_GUN:GECIKME_GUN + GUN] for r in ESIK], axis=0), 24)
ekle(KOTA, 1.2 * np.exp(0.8 * zort) * (0.6 + 0.6 * yuk))


def rampa(a, b, tepe, idx):
    h0, h1 = int(a), min(int(np.ceil(b)), SAAT)
    k = np.arange(h0, h1)
    x = np.clip((k + 1 - a) / (b - a), 0, 1)
    w = np.minimum(1, b - k)                                     # son saatte yalnız arızadan önceki bölüm
    ekle(idx, tepe * (0.25 + 0.75 * x) * w, slice(h0, h1))


ETKI = np.zeros(SAAT)
olay_host = {}
for a in arizalar:
    e = TUR[a["tur"]][1]
    if a["onc"]:
        rampa(a["h"] - a["onc"], a["h"], 11 * a["siddet"], uyari(e))
    a["h"] = round(a["h"] * 3600) / 3600
    h0, h1 = int(a["h"]), min(int(np.ceil(a["h"] + a["sure"])), SAAT)
    for k in range(h0, h1):
        w = min(k + 1, a["h"] + a["sure"]) - max(k, a["h"])
        ORAN[k, ETIKET[e]] += 70 * a["siddet"] * w / len(ETIKET[e])
        ETKI[k] = max(ETKI[k], a["siddet"] * w)
for y in yanlis:
    rampa(y["h"] - y["onc"], y["h"], 11 * y["siddet"], uyari(TUR[y["tur"]][1]))
for b in bakim:
    ORAN[b:b + 6, ETIKET["maint"]] += 9.0 / len(ETIKET["maint"])
    ETKI[b:b + 6] = np.maximum(ETKI[b:b + 6], 0.12)

# ================================================================ metrikler
istek = 70000 * (0.55 + 0.6 * yuk) * np.exp(ar1(SAAT, 0.8, 0.05)) * np.linspace(1, 1.35, SAAT)
gec = 78 + 14 * yuk + 0.35 * np.maximum(yuzde["vcpu"] - 75, 0) + ar1(SAAT, 0.6, 2.5) + 95 * ETKI
hata = np.clip(0.035 * np.exp(ar1(SAAT, 0.5, 0.25)) + 1.1 * ETKI * R.uniform(0.6, 1.3, SAAT), 0.001, None)
gir = 620 * yuk * np.exp(ar1(SAAT, 0.85, 0.12)) + 180
cik = 1.55 * gir * np.exp(ar1(SAAT, 0.85, 0.10))
vm = np.rint(kul["vcpu"] / 1.42 * (1 + ar1(SAAT, 0.98, 0.01))).astype(int)
with open(CIKTI / "metrics.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow("timestamp vcpu_used vcpu_total vcpu_usage_percent memory_used_gb memory_total_gb memory_usage_percent disk_used_tb "
               "disk_total_tb disk_usage_percent api_requests_per_hour api_latency_ms error_rate_percent network_in_mbps "
               "network_out_mbps vm_count".split())
    for h in range(SAAT):
        w.writerow([fs(zt(h)), f"{kul['vcpu'][h]:.2f}", int(kap["vcpu"][h]), f"{yuzde['vcpu'][h]:.4f}",
                    f"{kul['memory'][h]:.2f}", f"{kap['memory'][h]:.1f}", f"{yuzde['memory'][h]:.4f}",
                    f"{kul['disk'][h]:.3f}", f"{kap['disk'][h]:.1f}", f"{yuzde['disk'][h]:.4f}", f"{istek[h]:.1f}",
                    f"{gec[h]:.2f}", f"{hata[h]:.4f}", f"{gir[h]:.2f}", f"{cik[h]:.2f}", vm[h]])

# ================================================================ ham loglar
N_CMP = 72
CMP = [f"cmp-a-{i:03d}" for i in range(1, 49)] + [f"cmp-b-{i:03d}" for i in range(1, N_CMP - 47)]
CTL = ["ctl-01", "ctl-02", "ctl-03"]
NET = ["net-01", "net-02", "net-03"]
for a in arizalar:
    e = TUR[a["tur"]][1]
    a["host"] = sec(CMP) if e in ("ovs", "libvirt", "hostdown") else sec(NET) if e == "l3" else \
        f"stor-{tam(1, 10):02d}" if e == "ceph" else sec(CTL)
PROJE = [(H.al(32), H.al(32)) for _ in range(40)]
NETW, ROUTER, IMG, FSID = [uid() for _ in range(60)], [uid() for _ in range(30)], [uid() for _ in range(12)], uid()
PID = {}


class Doldur(dict):
    def __init__(self, host, h, proj):
        super().__init__(host=host); self.h, self.p = h, proj

    def __missing__(self, k):
        self.uret(k)
        return self[k]

    def uret(self, k):
        s = self
        if k in ("inst", "port", "vol", "bk", "seg", "conn", "uuid"): s[k] = uid()
        elif k in ("msgid", "user", "acid"): s[k] = H.al(32)
        elif k == "rp": s[k] = s["host"]
        elif k == "projid": s[k] = s.p[1]
        elif k == "retry": s[k] = sec([1, 1, 2, 4, 6, 8, 16, 32])
        elif k == "ctlip": s[k] = f"10.40.0.1{tam(1, 3)}"
        elif k == "ctl": s[k] = sec(CTL)
        elif k == "net": s[k] = sec(NETW)
        elif k == "router": s[k] = sec(ROUTER)
        elif k == "img": s[k] = sec(IMG)
        elif k == "fsid": s[k] = FSID
        elif k == "vni": s[k] = tam(1001, 16000)
        elif k == "cip": s[k] = f"10.{tam(200, 202)}.{tam(0, 255)}.{tam(2, 250)}"
        elif k == "len": s[k] = tam(400, 180000)
        elif k == "rtime": s[k] = f"{R.uniform(2.2, 28):.7f}"
        elif k == "secs": s[k] = f"{R.uniform(1.5, 60):.2f}"
        elif k == "free": s[k] = tam(900, 7900)
        elif k in ("fvcpu", "fmb", "fdisk", "flavor"):
            v, m, f = sec([(2, 4, "gp1.small"), (4, 8, "gp1.medium"), (4, 16, "mem1.medium"), (8, 32, "gp1.large")])
            s.update(fvcpu=v, fmb=m * 1024, fdisk=sec([20, 40, 80, 100]), flavor=f)
        elif k in ("mfree", "mpct", "mtot", "swap", "mused", "mcap", "ksm"):
            t, p = 768 * 1024, R.uniform(1.2, 5.5)
            s.update(mtot=t, mfree=int(t * p / 100), mpct=f"{p:.1f}", swap=tam(0, 9000), mcap=t - 16384,
                     mused=t - 16384 - tam(0, 12000), ksm=tam(200000, 4000000))
        elif k in ("btarget", "bactual"):
            t = sec([4, 8, 16, 32]) * 1024 * 1024; s.update(btarget=t, bactual=int(t * R.uniform(1.05, 1.3)))
        elif k.startswith("q_"):
            u, pc = tam(20, 180), R.uniform(0.86, 0.99); l = int(u / pc) + 1
            g = u * 90; p = int(u * 1.6)
            s.update(q_inst_u=u, q_inst_l=l, q_inst_p=int(100 * u / l), q_cores_u=4 * u, q_cores_l=4 * l, q_ram_u=8192 * u,
                     q_ram_l=8192 * l, q_gb_u=g, q_gb_l=90 * l, q_gb_p=int(100 * u / l), q_vol_l=2 * l, q_port_u=p,
                     q_port_l=int(1.6 * l) + 1, q_port_p=int(100 * p / (int(1.6 * l) + 1)))
        elif k == "vsize": s[k] = sec([50, 100, 200, 250, 500, 1000])
        elif k == "svc": s[k] = sec(["svc-backup", "svc-monitoring", "jenkins"])
        elif k in ("pool", "ovf", "ovfuse", "chk"):
            o = tam(12, 20); s.update(pool=10, ovf=20, ovfuse=o, chk=10 + o)
        elif k in ("ncq", "thq", "nthq"):
            t = sec([20, 40, 80, 160]); s.update(thq=t, ncq=t + 1, nthq=2 * t)
        elif k in ("mcin", "mcmax"): s.update(mcin=10, mcmax=10)
        elif k in ("ncand", "nhost3"): s[k] = tam(0, 3)
        elif k in ("nhost", "nhost2"): s[k] = N_CMP - tam(0, 4)
        elif k == "attempt": s[k] = sec([2, 3])
        elif k in ("osd1", "osd2"): s[k] = tam(0, 119)
        elif k == "stor": s[k] = f"stor-{tam(1, 10):02d}"
        elif k == "nslow": s[k] = tam(3, 420)
        elif k == "cephpct": s[k] = f"{yuzde['disk'][s.h]:.1f}"
        elif k in ("degobj", "totobj", "degpct", "pgs"):
            t, p = int(kul["disk"][s.h] * 1e12 / 4.2e6), R.uniform(0.4, 9)
            s.update(totobj=t, degobj=int(t * p / 100), degpct=f"{p:.3f}", pgs=tam(12, 380))
        elif k == "mbps": s[k] = f"{R.uniform(18, 95):.1f}"
        elif k == "lat_ms": s[k] = f"{R.uniform(55, 900):.1f}"
        elif k in ("hb", "elapsed"):
            e = R.uniform(62, 1800); s.update(elapsed=f"{e:.3f}", hb=fs(zt(s.h) - timedelta(seconds=e)))
        elif k in ("dead", "nagents"): s.update(dead=tam(1, 3), nagents=N_CMP + 9)
        elif k == "netnode": s[k] = sec(NET)
        elif k == "hexn": s[k] = f"{tam(0x1000, 0x9ffff):08x}"
        else: raise KeyError(k)


aktif = defaultdict(dict)                                        # saat → etiket → arızalı sunucu
for a in arizalar:
    for k in range(int(a["h"] - (a["onc"] or 0)), min(int(a["h"] + a["sure"]) + 1, SAAT)):
        aktif[k][TUR[a["tur"]][1]] = a["host"]
KAT = {"ERR": "timeout db_connection resource_exhausted quota_exceeded auth_failure network_error scheduler_error io_error".split(),
       "WARN": "slow_response memory_pressure connection_pool_warn scheduler_degradation quota_pressure disk_io_degradation cascade_indicator".split()}
SRV = "nova_api nova_compute nova_scheduler keystone neutron cinder".split()
lf = open(CIKTI / "log_features.csv", "w", newline="")
lw = csv.writer(lf)
lw.writerow(["timestamp"] + [f"{s}_errors" for s in SRV] + [f"{k}_count" for k in KAT["ERR"]] + ["critical_count"] +
            [f"{k}_count" for k in KAT["WARN"]] + ["total_errors", "total_warning_count", "total_log_count", "error_log_ratio"])
ham = io.TextIOWrapper(gzip.GzipFile(CIKTI / "raw_logs.csv.gz", "wb", mtime=0), encoding="utf-8", newline="")
rw = csv.writer(ham)
rw.writerow("timestamp host program service_group level logger category event_id raw_line".split())
toplam = 0
# gama-Poisson: sayımlar Poisson'dan daha dağınık (gerçek loglardaki gibi)
for h in range(SAAT):
    n = R.poisson(ORAN[h] * R.gamma(8, 1 / 8, len(TEMPLATES)))
    # bir arıza saat ortasında başlarsa arıza iletileri başlangıçtan sonra yazılır
    bas = {TUR[a["tur"]][1]: (a["h"] - h) for a in arizalar if int(a["h"]) == h}
    satir = []
    for i in np.flatnonzero(n):
        kat, lvl, prog, log, ctx, ins, msg, etk = TEMPLATES[i]
        e0 = [bas[e] for e in etk if e in bas and lvl != "WARNING" and "gen" not in etk]
        for _ in range(n[i]):
            ms = int(R.uniform(e0[0] if e0 else 0, 1) * 3599999)
            ilgili = [aktif[h][e] for e in etk if e in aktif[h]] if h in aktif else []
            if prog == "nova-compute" or prog == "neutron-openvswitch-agent":
                host = ilgili[0] if ilgili and ilgili[0].startswith("cmp") and R.random() < 0.7 else sec(CMP)
            elif prog in ("neutron-l3-agent", "neutron-dhcp-agent"):
                host = ilgili[0] if ilgili and ilgili[0].startswith("net") and R.random() < 0.7 else sec(NET)
            else:
                host = sec(CTL)
            pid = PID.setdefault((host, prog), tam(1000, 35000))
            pr = sec(PROJE)
            d = Doldur(host, h, pr)
            c = {"req": f"[None req-{uid()} {pr[0]} {pr[1]} - - default default] ",
                 "sys": f"[None req-{uid()} - - - - - -] ", "none": "[-] "}[ctx]
            t = (BAS + timedelta(hours=h, milliseconds=ms)).strftime("%Y-%m-%d %H:%M:%S.") + f"{ms % 1000:03d}"
            govde = msg.format_map(d)
            if ins:
                govde = f"[instance: {d['inst']}] " + govde
            satir.append((t, host, prog, PROG_GROUP[prog], lvl, log, kat, "", f"{t} {pid} {lvl} {log} {c}{govde}"))
    satir.sort()
    rw.writerows(satir); toplam += len(satir)
    say = Counter((s[3], s[6], s[4]) for s in satir)
    T = lambda f: sum(v for k, v in say.items() if f(*k))
    err, warn = T(lambda g, k, l: l != "WARNING"), T(lambda g, k, l: l == "WARNING")
    tum = int(istek[h] * 1.25 + R.normal(6000, 300)) + err + warn
    lw.writerow([fs(zt(h))] + [T(lambda g, k, l: g == s and l != "WARNING") for s in SRV] +
                [T(lambda g, k, l: k == x) for x in KAT["ERR"]] + [T(lambda g, k, l: l == "CRITICAL")] +
                [T(lambda g, k, l: k == x) for x in KAT["WARN"]] + [err, warn, tum, f"{err / tum:.8f}"])
ham.close(); lf.close()

# ================================================================ olay dosyaları
tepe = lambda x, a, b: float(x[int(a):max(int(np.ceil(b)), int(a) + 1)].max())
E = []
for a in arizalar:
    kind, _, _, srv, kok, _ = TUR[a["tur"]]
    s, b = zt(a["h"]), zt(a["h"]) + timedelta(minutes=round(a["sure"] * 60))
    sev = "SEV2" if a["siddet"] > 1.25 else "SEV3" if a["siddet"] > 0.8 else "SEV4"
    E.append([s, b, a["tur"], kind, sev, zt(a["h"] - a["onc"]) if a["onc"] else None, srv, a["host"], sec(kok),
              f"{a['tur'].replace('_', ' ')} on {a['host']}", a])
for b in bakim:
    E.append([zt(b), zt(b + 5.5), "maintenance_window", "maintenance", "MAINT", None, "nova-compute, neutron-openvswitch-agent (rolling)",
              "", "Monthly OS patching", "Planned maintenance window", None])
for a, b, tur, srv, mt in degisim:
    E.append([zt(a), zt(b), tur, "change", "CHANGE", None, srv, "", "", mt, None])
E.sort(key=lambda x: x[0])
say = Counter()
with open(CIKTI / "events.csv", "w", newline="") as f, open(CIKTI / "incidents.csv", "w", newline="") as g, \
        open(CIKTI / "mudahaleler.csv", "w", newline="", encoding="utf-8") as q:
    w, v, z = csv.writer(f), csv.writer(g), csv.writer(q)
    w.writerow("event_id event_type kind severity precursor_start start end duration_min affected_services affected_hosts root_cause "
               "description peak_error_rate_pct peak_api_latency_ms".split())
    v.writerow("start duration_h buildup_h event_id event_type kind severity".split())
    z.writerow("event_id zaman yapilan_islem sonuc".split())
    for s, b, tur, kind, sev, onc, srv, hst, kok, mt, a in E:
        on = "CHG" if kind == "change" else "EV"; say[on] += 1
        kim = f"{on}-{say[on]:04d}"
        h0, h1 = (s - BAS).total_seconds() / 3600, (b - BAS).total_seconds() / 3600
        pk = ["", ""] if kind == "change" else [f"{tepe(hata, h0, h1):.2f}", f"{tepe(gec, h0, h1):.0f}"]
        w.writerow([kim, tur, kind, sev, fs(onc) if onc else "", fs(s), fs(b), round((b - s).total_seconds() / 60), srv, hst, kok, mt] + pk)
        if a:
            a["id"] = kim
            v.writerow([fs(s.replace(second=0)), max(1, round(a["sure"])), f"{a['onc'] or 0:.1f}", kim, tur, kind, sev])
            for j, isl in enumerate(TUR[tur][5]):
                z.writerow([kim, fs(s + (b - s) * (0.45 + 0.5 * j)), isl, "çözdü" if j == 1 else "kısmen"])
with open(CIKTI / "kapasite_plan.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow("kayit_tarihi gerceklesen_tarih tur kaynak miktar aciklama".split())
    for k in sorted(plan):
        w.writerow([gunler[max(k[0], 0)].date(), gunler[k[1]].date(), *k[2:]])
with open(CIKTI / "tasarim_gercegi.json", "w", encoding="utf-8") as f:    # model girdisi DEĞİL
    json.dump({"uyari": "Sentetik verinin üretim gerçeği; model girdisi olarak kullanılamaz.", "tohum": TOHUM,
               "yanlis_alarmlar": [{"baslangic": fs(zt(y["h"] - y["onc"])), "bitis": fs(zt(y["h"])), "tur": y["tur"]} for y in yanlis],
               "gunluk_talep_pp": {r: [round(float(x), 4) for x in talep[r][0][GECIKME_GUN:]] for r in ESIK}}, f, ensure_ascii=False, indent=1)
print("log satırı", toplam, "| arıza", len(arizalar), "öncüllü", sum(a["onc"] is not None for a in arizalar))
