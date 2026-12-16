"""Şekillerin ortak son düzeni: Türkçe ondalık virgül ve gün.ay.yıl tarih etiketleri."""
from __future__ import annotations

import matplotlib.dates as mdates
from matplotlib.ticker import ScalarFormatter


class Virgul(ScalarFormatter):
    def __call__(self, x, pos=None):
        return super().__call__(x, pos).replace(".", ",")


def duzenle(fig):
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            f = axis.get_major_formatter()
            if type(f) is ScalarFormatter:
                axis.set_major_formatter(Virgul())
            elif isinstance(f, (mdates.AutoDateFormatter, mdates.ConciseDateFormatter)) or type(f).__name__ == "_DateFormatter":
                a, b = axis.get_view_interval()
                axis.set_major_formatter(mdates.DateFormatter("%m.%Y" if b - a > 150 else "%d.%m"))
    return fig
