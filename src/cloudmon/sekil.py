"""Şekillerin ortak son düzeni (Tez Yazım Kılavuzu 3.2 ve 3.6).

- Türkçe ondalık virgül ve gün.ay.yıl tarih etiketleri,
- Times biçimli yazı tipi; şekil basılacağı genişlikte (15 cm) çizilir, böylece içindeki yazı 8 punto altına inmez,
- çok parçalı şekillerde her parçanın altında (a), (b), ... harfi.
"""
from __future__ import annotations

import matplotlib
import matplotlib.dates as mdates
from matplotlib.text import Text
from matplotlib.ticker import ScalarFormatter

GENISLIK = 15 / 2.54      # metin alanı genişliği (inç)
PUNTO = 8.5
matplotlib.rcParams.update({"font.family": "STIXGeneral", "mathtext.fontset": "stix", "axes.unicode_minus": True})


class Virgul(ScalarFormatter):
    def __call__(self, x, pos=None):
        t = super().__call__(x, pos).replace(".", ",")
        return f"{x:,.0f}".replace(",", ".") if abs(x) >= 1000 and "," not in t else t


def duzenle(fig, oran: float | None = None):
    """oran: yükseklik/genişlik; verilmezse şeklin kendi oranı korunur."""
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            f = axis.get_major_formatter()
            if type(f) is ScalarFormatter:
                axis.set_major_formatter(Virgul())
            elif isinstance(f, (mdates.AutoDateFormatter, mdates.ConciseDateFormatter)) or type(f).__name__ == "_DateFormatter":
                a, b = axis.get_view_interval()
                axis.set_major_formatter(mdates.DateFormatter("%m.%Y" if b - a > 150 else "%d.%m"))
    # parçalar: ikiz eksenler (twinx) ve kapatılmış eksenler sayılmaz
    parca, yer = [], set()
    for ax in fig.axes:
        k = tuple(round(v, 3) for v in ax.get_position().bounds)
        if ax.axison and k not in yer:
            yer.add(k)
            parca.append(ax)
    if len(parca) > 1:
        for h, ax in zip("abcdefgh", parca):
            x = ax.get_xlabel()
            ax.set_xlabel(f"{x}\n({h})" if x else f"({h})")
    w, y = fig.get_size_inches()
    fig.set_size_inches(GENISLIK, GENISLIK * (oran or y / w))
    for t in fig.findobj(Text):
        t.set_fontsize(PUNTO)
    for ax in fig.axes:
        ax.tick_params(labelsize=PUNTO)
        for c in ax.lines:
            c.set_markersize(min(c.get_markersize(), 4))
        a, b = ax.get_xlim()
        if type(ax.xaxis.get_major_formatter()).__name__ == "DateFormatter" and b - a > 150:
            ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=range(1, 13, 2)))
    fig.tight_layout()
    return fig
