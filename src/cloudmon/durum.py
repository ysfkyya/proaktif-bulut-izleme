"""Arka plan koşularının durumu:  python -m cloudmon.durum  (ya da: make durum)

Biten/toplam iş, çalışan süreç, hata kayıtları, kalan süre tahmini.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime

from cloudmon import config as C


def asama2() -> None:
    from cloudmon.asama2 import DONE, RUNS
    total = (len(C.RESOURCES) * len(C.POOLS) * len(C.MODELS) * len(C.SELECTION_METHODS)
             * len(C.K_VALUES))
    done = sorted(DONE.glob("*.done")) if DONE.exists() else []
    alive = subprocess.run(["pgrep", "-f", "cloudmon.asama2"], capture_output=True, text=True).stdout.split()
    print(f"Aşama 2 deneyleri: {len(done)}/{total} tamam; süreç {'ÇALIŞIYOR' if alive else 'çalışmıyor'}")
    by_model: dict[str, list[float]] = {}
    for f in RUNS.glob("*.json"):
        j = json.loads(f.read_text(encoding="utf-8"))
        if j.get("durum") == "tamam":
            by_model.setdefault(j["model"], []).append(j["toplam_sn"])
    for m in C.MODELS:
        # kimlik: kaynak__havuz__model__yöntem__k — seçim yöntemi adları (lasso, lgbm) modelle çakışır
        n_done = sum(1 for d in done if d.stem.split("__")[2] == m)
        t = by_model.get(m, [])
        print(f"  {m:9s} {n_done:3d}/{total // len(C.MODELS)}"
              + (f"  ort. {sum(t) / len(t):.0f} sn/iş" if t else ""))
    if done and alive and len(done) < total:
        first = min(d.stat().st_mtime for d in done)
        last = max(d.stat().st_mtime for d in done)
        rate = (last - first) / max(len(done) - 1, 1)
        print(f"  tahmini kalan süre: ~{(total - len(done)) * rate / 60:.0f} dk "
              f"(son biten: {datetime.fromtimestamp(last):%H:%M})")
    log = C.ROOT / "logs" / "asama2.log"
    if log.exists():
        errs = [ln for ln in log.read_text(encoding="utf-8").splitlines() if "HATA" in ln]
        print(f"  hata kaydı: {len(errs)}" + ("" if not errs else "\n   " + "\n   ".join(errs[-5:])))


def taban() -> None:
    parts = C.STAGE2_DIR / "taban"
    n = len(list(parts.glob("*.json"))) if parts.exists() else 0
    alive = subprocess.run(["pgrep", "-f", "cloudmon.taban"], capture_output=True, text=True).stdout.split()
    print(f"Taban çizgileri: {n}/18 tamam; süreç {'ÇALIŞIYOR' if alive else 'çalışmıyor'}")


def asama3() -> None:
    done_dir = C.ROOT / "logs" / "asama3"
    done = sorted(done_dir.glob("*.done")) if done_dir.exists() else []
    alive = subprocess.run(["pgrep", "-f", "cloudmon.asama3"], capture_output=True, text=True).stdout.split()
    if not done and not alive:
        return
    from cloudmon.asama3 import chunks, task_list
    n_main = len(task_list(False, False))
    n_ek = len(C.RESOURCES) * len(C.EXTRA_FAMILIES) * len(chunks())
    n_m = sum(1 for d in done if d.stem.split("__")[1] == C.FINAL_FAMILY or d.stem.startswith("taban"))
    print(f"Aşama 3 tahmin: ana {n_m}/{n_main}, ek {len(done) - n_m}/{n_ek}; "
          f"süreç {'ÇALIŞIYOR' if alive else 'çalışmıyor'}")
    if done and alive:
        first = min(d.stat().st_mtime for d in done)
        last = max(d.stat().st_mtime for d in done)
        rate = (last - first) / max(len(done) - 1, 1)
        kalan = (n_main - n_m) if n_m < n_main else (n_ek - len(done) + n_m)
        print(f"  tahmini kalan süre: ~{kalan * rate / 60:.0f} dk (son biten: {datetime.fromtimestamp(last):%H:%M})")
    log = C.ROOT / "logs" / "asama3.log"
    if log.exists():
        errs = [ln for ln in log.read_text(encoding="utf-8").splitlines() if "HATA" in ln]
        print(f"  hata kaydı: {len(errs)}" + ("" if not errs else "\n   " + "\n   ".join(errs[-5:])))


def main() -> None:
    asama2()
    taban()
    asama3()


if __name__ == "__main__":
    main()
