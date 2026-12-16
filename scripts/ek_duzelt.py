"""Kaynak .tex dosyalarında sayıdan sonra gelen ekleri (atıf ve makro) okunuşa göre düzeltir.

\\autoref{x}'de ve \\Makro{}'nin gibi yerlerde ünlü uyumunu ve d/t seçimini düzeltir; atıf numaraları tez.aux'tan,
makro değerleri uretilen/*.tex'ten okunur. Önce tez derlenmiş olmalıdır. Kullanım: python scripts/ek_duzelt.py [--yaz]
"""
import glob
import re
import sys

from ek_denetimi import OKUNUS, ONLAR

KOK = "kou-fbe-latex-tez/"
UNLU_BAS = {0: False, 1: False, 2: True, 3: False, 4: False, 5: False, 6: True, 7: True, 8: False, 9: False}


def okunus(v: str):
    """(son ünlü, sert mi, ünlüyle mi bitiyor)"""
    v = v.replace("\\%", "").replace("\\", "")
    v = v.split("/")[-1].split(",")[-1] if re.search(r"[/,]", v) else v.split(".")[-1]
    if not v.isdigit():
        return None
    n = int(v)
    if n % 10 or n == 0:
        return (*OKUNUS[n % 10], UNLU_BAS[n % 10])
    if n % 100:
        return (*ONLAR[(n // 10) % 10], (n // 10) % 10 in (2, 5))
    if n % 1000:
        return ("ü", False, False)
    return ("i", False, False)


def ek(e: str, o) -> str:
    u, sert, unlulu = o
    dar = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[u]
    gen = "a" if u in "aıou" else "e"
    d = "t" if sert else "d"
    if re.fullmatch(r"[dt][ae](n|ki)?", e):
        return d + gen + e[2:]
    if re.fullmatch(r"[dt][ıiuü]r", e):
        return d + dar + "r"
    m = re.fullmatch(r"(s?)([ıiuü])(n[ıiuü]n|n[dt][ae]n?|n[ıiuü]|n[ae])?", e)      # iyelik: 22'si, 22'sini, 9'unda
    if m and (m.group(1) or m.group(3) or e in "ıiuü"):
        s = ("s" if unlulu else "") + dar
        k = m.group(3) or ""
        if k:
            k = re.sub("[ae]", gen, re.sub("[ıiuü]", dar, k))
        return s + k
    if re.fullmatch(r"nd[ae](n|ki)?", e):
        return d + gen + e[3:]
    if re.fullmatch(r"y?[ae]", e):
        return ("y" if unlulu else "") + gen
    return e


def main(yaz: bool) -> None:
    aux = open(KOK + "tez.aux", encoding="utf-8").read()
    A = {k: v.strip("{}").rstrip(".") for k, v in re.findall(r"\\newlabel\{([^}]+)\}\{\{(\{?[^{}]*\}?)\}", aux)}
    M = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", "".join(open(f, encoding="utf-8").read()
                                                                  for f in glob.glob(KOK + "uretilen/*.tex"))))
    n = 0
    for f in glob.glob(KOK + "bolumler/yeni/*.tex"):
        s = open(f, encoding="utf-8").read()

        def degis(m):
            nonlocal n
            v = A.get(m.group(2)) if m.group(2) else M.get(m.group(3))
            o = okunus(v) if v else None
            yeni = ek(m.group(4), o) if o else m.group(4)
            if m.group(2) and re.fullmatch("s[ıiuü]", yeni):
                yeni = "y" + yeni[1:]
            if yeni != m.group(4):
                n += 1
                print(f"{f.split('/')[-1]}: {v}'{m.group(4)} -> '{yeni}")
            return m.group(1) + "'" + yeni
        s2 = re.sub(r"((?:\\(?:autoref|ref|eqref)\{([^}]+)\}|\\([A-Z]\w+)(?:\{\})?)\)?)'([a-zçğıöşü]+)", degis, s)
        if yaz and s2 != s:
            open(f, "w", encoding="utf-8").write(s2)
    print(n, "ek")


if __name__ == "__main__":
    main("--yaz" in sys.argv)
