#!/usr/bin/env python3
"""Offline checks on a Malt client message: language, brief gaps, warnings, quote maths.

Usage:
  malt_check.py brief.txt [--rate 600 --days 10 --fee 10] [--json]
  cat brief.txt | malt_check.py - --rate 600 --days 10
Stdlib only. Nothing leaves the machine.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata

STOPWORDS = {
    "fr": "le la les des une est pour nous vous avec dans sur pas que qui sont notre votre bonjour mission besoin".split(),
    "en": "the and for with you we our your are this that have need project would looking hello".split(),
    "es": ("el los las un una unos para con por que nuestro nuestra nuestros vuestro necesitamos proyecto hola somos "
           "esta del buscamos sería cuál su sus al como más días desarrollador gracias").split(),
    "de": "der die das und für mit wir sie ist ein eine nicht unser ihr projekt hallo suchen brauchen".split(),
    "nl": "de het een en voor met wij jullie zijn niet ons onze project hallo zoeken nodig graag van".split(),
    "it": "il lo gli una per con che sono nostro vostro progetto ciao abbiamo cerchiamo della siamo".split(),
}

# Each gap: a list of regexes; if none matches, the brief is missing it.
GAPS = {
    "budget": [r"\d[\d\s.,]*\s?(?:€|eur|k€|euros?)\b", r"€\s?\d", r"\bbudget\b", r"\btjm\b", r"\bday rate\b",
               r"\btarif\b", r"\bpresupuesto\b", r"\bbudgetrahmen\b", r"\bstundensatz\b", r"\btagessatz\b"],
    "start date": [r"\bd[ée]but\b", r"\bd[ée]marr", r"\bstart", r"\basap\b", r"\bd[eè]s que\b", r"\bcomenzar\b",
                   r"\binicio\b", r"\bbeginn", r"\bab sofort\b", r"\bstarten\b", r"\bbegin\b", r"\b(?:janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre)\b",
                   r"\b(?:january|february|march|april|june|july|august|september|october|november|december)\b",
                   r"\b(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)\b",
                   r"\b(?:januar|februar|m[äa]rz|juni|juli|oktober|dezember|januari|februari|maart|mei|augustus)\b",
                   r"\b(?:gennaio|febbraio|aprile|maggio|giugno|luglio|settembre|ottobre|dicembre)\b",
                   r"\b[àa] partir d", r"\bdal\b", r"\bvanaf\b",
                   r"\b\d{1,2}[/.]\d{1,2}(?:[/.]\d{2,4})?\b"],
    "duration or deadline": [r"\d+\s?(?:jours?|days?|d[ií]as|tage?n?|dagen|giorni|semaines?|weeks?|semanas|wochen|weken|settimane|mois|months?|meses|monate?n?|maanden|mesi)\b",
                             r"\bdeadline\b", r"\b[ée]ch[ée]ance\b", r"\bavant le\b", r"\bbefore\b", r"\bfecha l[ií]mite\b",
                             r"\bfrist\b", r"\bbis zum\b", r"\bdurée\b", r"\bduration\b", r"\bdur[ae]\b", r"\blaufzeit\b", r"\blooptijd\b"],
    "remote or on-site": [r"t[ée]l[ée]travail", r"\bremote\b", r"\bsur site\b", r"\bon[- ]site\b", r"\bpr[ée]sentiel",
                          r"\bdistancia\b", r"\bremoto\b", r"\bpresencial\b", r"\bvor ort\b", r"\bhomeoffice\b",
                          r"\bop locatie\b", r"\bthuiswerk", r"\bin sede\b", r"\bhybrid", r"\bhybride\b", r"\bfull[- ]?remote\b"],
    "deliverables": [r"\blivrable", r"\bdeliverable", r"\bentregable", r"\bergebnis", r"\boplevering",
                     r"\bcahier des charges\b", r"\bspecs?\b", r"\bsp[ée]cification", r"\bscope\b", r"\bp[ée]rim[eè]tre\b",
                     r"\balcance\b", r"\bumfang\b", r"\bpflichtenheft\b", r"\bdoel\b", r"\bobjectif", r"\bgoal"],
}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?:\+|00)\d[\d\s().-]{7,}\d|\b0\d(?:[\s.-]?\d{2}){4}\b")
OFF_PLATFORM = [r"whats\s?app", r"telegram", r"\b(?:on|via|sur|par|op|su|per) signal\b", r"skype", r"wechat", r"hors (?:de )?malt", r"en dehors de malt",
                r"outside (?:of )?malt", r"off[- ]platform", r"sans passer par malt", r"without malt", r"fuera de malt",
                r"au[sß]erhalb von malt", r"buiten malt", r"fuori da malt", r"factur\w* directement", r"invoice (?:me|us) directly",
                r"pay you directly", r"vous payer directement", r"virement direct", r"avoid (?:the )?(?:malt )?(?:fees|commission)",
                r"[ée]viter (?:les )?(?:frais|commission)", r"evitar (?:la )?comisi[óo]n", r"malt[- ]geb[üu]hren sparen"]
SCAM = {
    "cheque/check payment": [r"\bch[eè]que\b", r"\bcheck\b.*\b(?:deposit|mail)", r"\bcheque\b"],
    "you buy equipment or software from 'our vendor'": [r"\bour vendor\b", r"\bnotre fournisseur\b", r"\bbuy (?:the )?(?:equipment|software|laptop)\b", r"\bacheter (?:le |du )?mat[ée]riel\b"],
    "upfront payment or fee asked from you": [r"\bfrais d'inscription\b", r"\bregistration fee\b", r"\bpay (?:a |the )?(?:fee|deposit)\b", r"\bpayer (?:des |les )?frais\b", r"\btraining fee\b"],
    "crypto payment": [r"\busdt\b", r"\bbitcoin\b", r"\bcrypto\b", r"\bbtc\b"],
    "interview only by chat app": [r"interview (?:on|via|by) (?:telegram|whatsapp|signal)", r"entretien (?:sur|via|par) (?:telegram|whatsapp|signal)"],
}


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower()


def guess_language(text: str) -> str:
    words = re.findall(r"[a-zà-ÿß]+", _norm(text))
    scores = {lang: sum(w in set(sw) for w in words) for lang, sw in STOPWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "unknown"


MONEY = [r"\d[\d\s.,]*\s?(?:€|eur|k€|euros?)\b", r"€\s?\d"]


def _has_budget(t: str) -> bool:
    if any(re.search(p, t) for p in MONEY):
        return True
    # "what would your budget be?" is the client asking, not giving one
    statements = [x for x in re.split(r"(?<=[.!?\n])", t) if not x.strip().endswith("?")]
    return any(re.search(p, x) for x in statements for p in GAPS["budget"])


def find_gaps(text: str) -> list[str]:
    t = _norm(text)
    out = []
    for name, pats in GAPS.items():
        found = _has_budget(t) if name == "budget" else any(re.search(p, t) for p in pats)
        if not found:
            out.append(name)
    return out


def find_flags(text: str) -> list[str]:
    t = _norm(text)
    flags = []
    if EMAIL.search(text) and "@malt" not in t:
        flags.append("off-platform: an email address is in the message")
    if PHONE.search(text):
        flags.append("off-platform: a phone number is in the message")
    hits = [p for p in OFF_PLATFORM if re.search(p, t)]
    if hits:
        flags.append("off-platform: asks to talk or be paid outside Malt")
    for label, pats in SCAM.items():
        if any(re.search(p, t) for p in pats):
            flags.append(f"scam pattern: {label}")
    return flags


def quote(rate: float, days: float, fee_pct: float = 10.0) -> dict:
    if rate <= 0 or days <= 0 or not 0 <= fee_pct < 100:
        raise ValueError("rate and days must be > 0, fee between 0 and 100")
    gross = round(rate * days, 2)
    fee = round(gross * fee_pct / 100, 2)
    return {"day_rate": rate, "days": days, "quote_total_excl_vat": gross,
            "malt_fee_pct": fee_pct, "malt_fee": fee, "you_receive_excl_vat": round(gross - fee, 2)}


def analyse(text: str, rate: float | None = None, days: float | None = None, fee_pct: float = 10.0,
            lang: str | None = None) -> dict:
    flags = find_flags(text)
    # with a warning the reply is about the warning, not about the brief
    out = {"language": lang or guess_language(text), "missing": [] if flags else find_gaps(text), "flags": flags}
    if rate and days:
        out["quote"] = quote(rate, days, fee_pct)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="text file with the client's message, or - for stdin")
    ap.add_argument("--rate", type=float, help="your day rate, excl. VAT")
    ap.add_argument("--days", type=float, help="days you estimate")
    ap.add_argument("--fee", type=float, default=10.0, help="Malt freelancer fee %% (5-10, shown on your Malt quote; default 10)")
    ap.add_argument("--lang", help="force the language (fr, en, es, de, nl, it) if the guess is wrong")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    text = sys.stdin.read() if a.file == "-" else open(a.file, encoding="utf-8").read()
    res = analyse(text, a.rate, a.days, a.fee, a.lang)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    print(f"language: {res['language']}")
    if res["flags"]:
        print("missing from the brief: (skipped: handle the warnings first)")
    else:
        print("missing from the brief: " + (", ".join(res["missing"]) or "nothing obvious"))
    for f in res["flags"]:
        print(f"WARNING {f}")
    if "quote" in res:
        q = res["quote"]
        print(f"quote: {q['days']:g} d x {q['day_rate']:g} = {q['quote_total_excl_vat']:.2f} excl. VAT; "
              f"Malt fee {q['malt_fee_pct']:g}% = {q['malt_fee']:.2f}; you receive {q['you_receive_excl_vat']:.2f} excl. VAT")
    return 0


if __name__ == "__main__":
    sys.exit(main())
