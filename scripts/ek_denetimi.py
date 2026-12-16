"""Tez PDF'inde atıf numaralarından sonra gelen Türkçe eklerin denetimi.

"Tablo 3.3'da" gibi, numaranın okunuşuna uymayan ekleri bulur (doğrusu "3.3'te").
Numaralar bölümler eklendikçe kaydığı için her derlemeden sonra çalıştırılmalıdır.
Kullanım: python scripts/ek_denetimi.py kou-fbe-latex-tez/tez.pdf
"""
from __future__ import annotations

import re
import subprocess
import sys

# Son sayının okunuşunun son ünlüsü ve sert ünsüzle bitip bitmediği
OKUNUS = {0: ("ı", False), 1: ("i", False), 2: ("i", False), 3: ("ü", True), 4: ("ö", True),
          5: ("e", True), 6: ("ı", False), 7: ("i", False), 8: ("i", False), 9: ("u", False)}
ONLAR = {1: ("u", False), 2: ("i", False), 3: ("u", False), 4: ("ı", True), 5: ("i", False),
         6: ("ı", True), 7: ("i", True), 8: ("e", False), 9: ("a", False)}
KALIN = set("aıou")


def bulunma_eki(sayi: int) -> str:
    """-da/-de/-ta/-te: son okunan sözcüğe göre (on, yirmi... ya da birler basamağı)."""
    if sayi % 10:
        unlu, sert = OKUNUS[sayi % 10]
    elif sayi % 100:
        unlu, sert = ONLAR[(sayi // 10) % 10]
    else:
        unlu, sert = ("ü", False)  # yüz
    return ("t" if sert else "d") + ("a" if unlu in KALIN else "e")


def main(pdf: str) -> int:
    text = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout
    hatalar = []
    for m in re.finditer(r"(Şekil|Tablo|Bölüm|Denklem) \(?(\d+(?:\.\d+)*)\)?[’'](n?d[ae]|t[ae])(?=n\b|ki\b|\b)", text):
        dogru = bulunma_eki(int(m.group(2).split(".")[-1]))
        if m.group(3) != dogru:
            hatalar.append(f"{m.group(0)}  →  {m.group(1)} {m.group(2)}’{dogru}")
    for h in sorted(set(hatalar)):
        print(h)
    print(f"{len(set(hatalar))} uyumsuz ek")
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "kou-fbe-latex-tez/tez.pdf"))
