import html
import re

TC = r"(?:t\s*[./]?\s*c\b\.?|tipo\s+(?:de\s+)?cambio|cambio)"
PARALELO = re.compile(
    rf"{TC}[\s:.,(]*(?:d[oó]lar\s+)?paralelo\b|(?:\bal|\bbs\.?|\bo|bolivianos|d[oó]lar(?:es)?)\s+paralelo\b"
    r"|\(\s*paralelo\s*\)|\bbinance\b|\busdt\b", re.I)
OFICIAL = re.compile(
    rf"{TC}[\s:.,(]*(?:d[oó]lar\s+)?oficial|{TC}\s*(?:del\s+)?bcb\b|d[oó]lar\s+oficial|\bal\s+oficial\b", re.I)
SIETE = re.compile(
    rf"{TC}(?:\s+(?:de|a|oficial))?[\s:.,(]*(?:bs\.?\s*)?(?:6[.,]9[67]|7(?:[.,]0+)?)(?![.,]?\d)", re.I)


def etiquetar(texto):
    t = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(texto or "")))
    t = re.sub(r"\s+", " ", t)
    par, siete = bool(PARALELO.search(t)), bool(SIETE.search(t))
    ofi = siete or bool(OFICIAL.search(t))
    if par and ofi:
        return "ambos"
    return "paralelo" if par else "oficial_7" if siete else "oficial" if ofi else "no_dice"
