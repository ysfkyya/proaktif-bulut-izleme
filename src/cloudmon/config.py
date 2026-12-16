"""Projenin tek yapılandırma kaynağı.

Tüm eşikler, dönem sınırları ve yollar buradan okunur; kodun başka hiçbir
yerinde sabit sayı yazılmaz. Her değerin gerekçesi DURUM.md karar günlüğündedir.
"""
from pathlib import Path

# --- Yollar ---------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "sentetik-veri"       # SENTETİK ham veri (uretec/uret.py; SHA256SUMS ile dondurulmuş)
DATA_INTERIM = ROOT / "data" / "interim"
DATA_PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
TABLES = RESULTS / "tables"
FIGURES = RESULTS / "figures"
LLM_DIR = RESULTS / "llm"
THESIS_GEN = ROOT / "kou-fbe-latex-tez" / "uretilen"  # otomatik .tex parçaları

METRICS_CSV = DATA_RAW / "metrics.csv"
RAW_LOGS_CSV = DATA_RAW / "raw_logs.csv.gz"
EVENTS_CSV = DATA_RAW / "events.csv"
# Yalnız çapraz kontrol için (model girdisi DEĞİL):
CHECK_LOG_FEATURES_CSV = DATA_RAW / "log_features.csv"
CHECK_INCIDENTS_CSV = DATA_RAW / "incidents.csv"

# --- Tekrarlanabilirlik ---------------------------------------------------
SEED = 42

# --- Veri dönemi ve kronolojik bölme (yönergeler §7) ----------------------
DATA_START = "2025-01-01 00:00:00"
DATA_END = "2026-06-30 23:00:00"
TRAIN_START, TRAIN_END = "2025-01-01", "2025-12-31 23:00:00"
VAL_START, VAL_END = "2026-01-01", "2026-03-31 23:00:00"
TEST_START, TEST_END = "2026-04-01", "2026-06-30 23:00:00"

# --- Kapasite eşikleri (yüzde) --------------------------------------------
# Yalnız EĞİTİM dönemindeki olay kayıtlarından türetildi (karar: 2026-11-29):
#   bellek: kapasite tükenmesi kaynaklı VM oluşturma hataları %80,5–85,5'te
#   vCPU  : aynı olaylarda vCPU %88–91
#   disk  : Ceph genişletme siparişleri küme %75 doluyken verildi
THRESHOLDS = {
    "vcpu": 85.0,
    "memory": 80.0,
    "disk": 75.0,
}

# Kaynak -> (kullanılan miktar, kurulu kapasite, yüzde) sütunları
RESOURCES = {
    "vcpu": ("vcpu_used", "vcpu_total", "vcpu_usage_percent"),
    "memory": ("memory_used_gb", "memory_total_gb", "memory_usage_percent"),
    "disk": ("disk_used_tb", "disk_total_tb", "disk_usage_percent"),
}

# Dönem adları (tablolarda kullanılan sıra)
PERIODS = {
    "egitim": (TRAIN_START, TRAIN_END),
    "dogrulama": (VAL_START, VAL_END),
    "test": (TEST_START, TEST_END),
}

# --- Aşama 0: veri denetimi parametreleri (yalnız betimsel) ---------------
# Bunlar model eşiği DEĞİLDİR; yalnız denetim raporundaki sayımlar içindir.
AUDIT_APPROACH_PP = 5.0     # "eşiğe yaklaşma" bandı: eşik - 5 yüzde puan
AUDIT_ROBUST_Z = 5.0        # aykırı değer sayımı: |x - medyan| / (1,4826·MAD) > 5
AUDIT_IQR_K = 3.0           # aykırı değer sayımı: Q1 - 3·IQR / Q3 + 3·IQR dışı

# --- Aşama 1: log ayrıştırma (Drain) --------------------------------------
# Drain YALNIZ eğitim dönemi loglarıyla eğitilir; doğrulama/test satırları
# yalnız eşleştirilir (yeni şablon öğrenilmez) → eşleşmeyen oran raporlanır.
DRAIN_SIM_TH = 0.4          # Drain benzerlik eşiği (drain3 varsayılanı)
DRAIN_DEPTH = 4             # Drain ağaç derinliği (drain3 varsayılanı)
# Eğitimde bundan az FARKLI günde görülen şablon "nadir" sayılır (yine özellik olur;
# ayrıca nadir şablonların toplamı ayrı bir özellik olarak eklenir)
LOG_TEMPLATE_MIN_DAYS = 5
LOGS_PARSED = DATA_INTERIM / "logs_parsed.parquet"
DRAIN_STATE = DATA_INTERIM / "drain_state.json"

# --- Aşama 1: özellik üretimi ---------------------------------------------
FEATURES_DAILY = DATA_PROCESSED / "features_daily.parquet"
FEATURES_HOURLY = DATA_PROCESSED / "features_hourly.parquet"
# Günlük dönüşümler (gün): gecikme, kayan pencere, eğim
DAILY_LAGS = [1, 7, 14, 28]
DAILY_ROLL = [7, 30]
DAILY_SLOPE = [7, 30, 90]
DAILY_LOG_ROLL = 7          # log serileri için kayan ortalama/std penceresi
DAILY_ROBUST_WIN = 28       # log robust z-skor için geçmiş pencere (bugün hariç)
# Saatlik dönüşümler (saat)
HOURLY_LAGS = [1, 24]
HOURLY_ROLL = [6, 24]
HOURLY_SLOPE = [24]
HOURLY_ROBUST_WIN = 168     # 1 hafta
# Kayan pencerelerde en az gözlem oranı (ısınma dönemini kısaltmak için)
ROLL_MIN_FRAC = 0.5

# --- Aşama 2: özellik + model seçimi (Bileşen 1) ---------------------------
# Hedef: oran = (U[d+h] - U[d]) / h ; U = günlük en yüksek kullanılan miktar.
# (Oran hedefi ufuklar arasında durağandır; ağaç modelleri için gerekli, doğrusal
#  modellerde ufuk başına ayrı model kurulduğundan eşdeğerdir.)
WARMUP_END = "2025-02-14"         # tüm günlük özelliklerin dolu olduğu ilk gün
MAX_HORIZON = 90
H_SELECT = [1, 7, 14, 30]         # birincil doğrulama metriği: bu ufukların ort. MASE'i
H_RANK = [7, 30, 90]              # özellik sıralaması bu ufuklardaki sıraların ortalaması
CORR_PRUNE = 0.95                 # |r| > 0,95 olan çiftlerden biri elenir (eğitimde)
NAN_MAX_FRAC = 0.2                # eğitim katmanında %20'den fazla eksik olan özellik elenir
K_VALUES = [25, 50, 100, "tumu"]
SELECTION_METHODS = ["pearson", "mi", "lasso", "lgbm"]
MODELS = ["ridge", "lasso", "lgbm", "xgb", "catboost"]
POOLS = {"metrik": ["metrik", "kapasite", "takvim"],
         "metrik_log": ["metrik", "kapasite", "takvim", "log"]}
N_HPO = 20                        # her kombinasyon için aynı arama bütçesi
TREE_H_PER_ORIGIN = 15            # ağaç modelleri: her başlangıç için örneklenen ufuk sayısı
# Yapısal takvim girdileri (k'ya sayılmaz; "ufuk" gibi): başlangıç ve HEDEF gününün
# haftanın günü (one-hot) + resmî tatil. Hedef oran (U[d+h]−U[d])/h iki günün haftalık
# konumuna bağlıdır; ilk koşuda (v1) yalnız d'nin takvimi vardı → ETS'nin gerisinde kalındı.
HEDEF_TAKVIM = True
# Eğitim içi zaman serisi CV: doğrulama blokları (başlangıç günleri); eğitim kısmı
# hedef günü bloğun başından önce biten satırlardır (arındırma).
INNER_FOLDS = [("2025-07-20", "2025-09-02"), ("2025-09-03", "2025-10-17"),
               ("2025-10-18", "2025-12-01")]
STAGE2_DIR = RESULTS / "asama2"

# --- Aşama 3: eşiğe kalan süre (TTT), kayan başlangıçlı geriye dönük test --------
# İlk başlangıç: 90 günlük ufuk modelinin ≥ 60 eğitim satırı olan ilk gün
# (WARMUP_END + 90 gün + ~60 gün). Son başlangıç: veri sonundan bir gün önce.
BACKTEST_START = "2025-07-15"
FINAL_FAMILY = "catboost"         # sentetik veride Aşama 2'de önceden belirlenen kuralla seçilen aile
EXTRA_FAMILIES = ["ridge", "lasso", "lgbm", "xgb"]   # ek tablo (karar: 2026-12-03)
TREE_REFIT_DAYS = 7               # ağaç modelleri haftada bir yeniden eğitilir
BASELINES_S3 = ["naif", "dogrusal_trend", "theil_sen", "ets"]
COEF_HORIZONS = [1, 7, 30, 90]    # SHAP için katsayıların saklandığı ufuklar
# Aralıklar
CONF_LEVELS = [0.80, 0.95]
CONF_MIN_CAL = 30                 # konformal: ufuk başına en az bu kadar geçmiş hata
BOOT_B = 500                      # trend için blok bootstrap yineleme sayısı
BOOT_BLOCK = 7                    # blok uzunluğu (gün; haftalık döngü)
TTT_NO_CROSS = MAX_HORIZON + 1    # 90 gün içinde kesişim öngörülmezse MAE'de kullanılan değer
STAGE3_DIR = RESULTS / "asama3"

# Doğrudan TTT: sağkalım modelleri (tamamlayıcı; S1/S2 testine GİRMEZ). Kararlar
# sonuç görülmeden sabitlendi (2026-12-16, DURUM.md): havuz ve seçim yöntemi Aşama 2'deki
# Ridge yapılandırmasından; k ve hiperparametre doğrulamada C-indeksi ile.
SURV_MODELS = ["cox", "rsf"]
SURV_REFIT_DAYS = {"cox": 1, "rsf": TREE_REFIT_DAYS}
SURV_MIN_EVENTS = 5               # eğitimde daha az aşım gözlemi varsa model kurulmaz → "90 günde yok"

# --- Aşama 4: log anomalisi ve arıza öngörüsü (S3) ------------------------------
STAGE4_DIR = RESULTS / "asama4"
FAIL_KINDS = ["incident", "degradation"]
FAIL_HORIZONS = [24, 6, 72]       # saat; ilki ana ufuk (H0/H1), diğerleri ikincil
FAIL_POOLS = {"log": ["log", "takvim"],            # S3 ana havuzu: ham loglardan
              "metrik_log": ["log", "takvim", "metrik", "kapasite"]}
FAIL_MODELS = ["lojistik", "lgbm"]
FAIL_START = "2025-01-08"         # 168 saatlik z-skor penceresinin dolduğu ilk gün
FAIL_FOLDS = [("2025-05-01", "2025-07-21"), ("2025-07-22", "2025-10-10"), ("2025-10-11", "2025-12-31")]
FAIL_MAX_FA_DAY = 1.0             # kabul edilebilir yanlış alarm epizodu / gün (önceden sabit)
FAIL_MIN_RECALL, FAIL_MIN_LEAD_H = 0.5, 1.0
ANOMALY_Q, CASCADE_Q = 0.995, 0.99   # eğitimde (olaysız saatlerde) öğrenilen yüzdelikler

# --- Aşama 5: öneri katmanı (S4) ---------------------------------------------
LLM_MODEL, LLM_EFFORT = "claude-opus-5-5", "medium"
LLM_REPEATS = 5
LLM_MAX_TOKENS = 8000
LLM_MAX_USD = 2.5                    # bütün deneyin harcama üst sınırı
LLM_PRICE = (4.0, 20.0)              # $/milyon belirteç (girdi, çıktı); Batch API yarısı
LLM_KEY_FILE = Path.home() / ".anthropic_key"     # proje dışında; içeriği hiçbir yere yazılmaz
S4_QUIET_HOURS = 24                  # sakin an: hiçbir olaya bu kadar yakın değil (= arıza ana ufku; DURUM.md 2026-12-16)
S4_TTT_NEAR = 30                     # gün
S4_ANOMALY_HOURS = 6                 # "aktif anomali" penceresi
S4_SCENARIOS = {"normal": 3, "esige_yakin": 3, "ariza_oncesi": 3, "ariza_ani": 2, "son_saat": 1}
S4_MAX_FABRICATION, S4_MIN_JACCARD, S4_MIN_COVERAGE, S4_MIN_EXTRA = 0.05, 0.8, 0.8, 1.0
