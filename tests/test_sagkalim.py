"""Sağkalım (doğrudan TTT) yardımcılarının birim testleri."""
import numpy as np
import pandas as pd

from cloudmon import config as C
from cloudmon.sagkalim import (cox_survival, first_below, log_baseline_hazard, restricted_mean, step_eval,
                                survival_rows)
from cloudmon.ttt import actual


def test_basamak_ve_medyan():
    s = step_eval(np.array([2.0, 5.0]), np.array([0.8, 0.4]), [1, 2, 4, 5, 9])
    assert s.tolist() == [1.0, 0.8, 0.8, 0.4, 0.4]
    assert first_below(s[None], 0.5).tolist() == [4.0]           # dördüncü sütun
    assert first_below(s[None], 0.1).tolist() == [C.TTT_NO_CROSS]


def test_asim_yoksa_beklenen_sure_ufuk():
    assert restricted_mean(np.ones((1, C.MAX_HORIZON)))[0] == C.MAX_HORIZON


def test_egitim_satirlari_gelecegi_gormez():
    """d'ye kadar gözlenen süre d − o'yu aşamaz ve olaylar gerçek TTT ile aynıdır."""
    d = pd.Timestamp("2025-12-20")
    for r in C.RESOURCES:
        T = survival_rows(r, C.WARMUP_END, d)
        assert (T["sure"] <= (d - T.index).days).all() and (T["sure"] >= 1).all()
        A = actual(r, T.index)
        assert not A["haric"].any()
        assert (A.loc[T["olay"], "ttt"] == T.loc[T["olay"], "sure"]).all()
        san = ~T["olay"]
        assert (A.loc[san, "ttt"].fillna(np.inf) > T.loc[san, "sure"]).all()


def test_cox_temel_tehlike_kutuphaneyle_ayni_ve_kararli():
    from sksurv.linear_model.coxph import BreslowEstimator
    rng = np.random.default_rng(0)
    sure, olay = rng.integers(1, 91, 200).astype(float), rng.random(200) < 0.6
    lp = rng.normal(0, 1, 200)                       # ılımlı skorlar: iki hesap aynı olmalı
    f = BreslowEstimator().fit(lp, olay, sure).get_survival_function(lp[:5])
    ref = np.vstack([step_eval(g.x, g.y, np.arange(1, 91)) for g in f])
    assert np.allclose(cox_survival(log_baseline_hazard(lp, olay, sure), lp[:5]), ref)
    S = cox_survival(log_baseline_hazard(lp * 40, olay, sure), lp * 40)    # uç skorlar
    assert np.isfinite(S).all() and (S >= 0).all() and (S <= 1).all()
    assert (np.diff(S, axis=1) <= 1e-12).all()
