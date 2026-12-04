import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "skill", "malt-replies", "scripts")
sys.path.insert(0, SCRIPTS)
import malt_check as mc  # noqa: E402

FR_FULL = ("Bonjour, nous cherchons un développeur Python pour une mission de 15 jours en télétravail, "
           "début le 4 janvier. Budget 600 € par jour. Livrables : une API et sa documentation.")
FR_VAGUE = "Bonjour, nous avons besoin d'aide sur notre site web. Pouvez-vous nous aider ?"
EN_OFF = ("Hello, we are looking for a designer for our project. Contact me on WhatsApp +33 6 12 34 56 78 "
          "or at john.doe@example.com, we pay you directly.")
EN_SCAM = ("Hello, you would need to buy the equipment from our vendor, we send you a cheque first. "
           "Interview on Telegram.")
ES = "Hola, necesitamos un desarrollador para nuestro proyecto de 3 meses, en remoto. Presupuesto 8000 €."
DE = "Hallo, wir suchen für unser Projekt einen Entwickler, ab sofort, 20 Tage, vor Ort in Berlin."
NL = "Hallo, wij zoeken voor ons project een ontwikkelaar, graag 10 dagen, thuiswerk mogelijk."
ES_B = ("Hola, buscamos un desarrollador backend para integrar Stripe en nuestra plataforma SaaS, unos 10 días, "
        "en remoto, a partir de enero. ¿Cuál sería tu presupuesto?")
EN_FEES = "Hi Julien, great profile. Let's discuss and we'll pay you directly to avoid Malt fees."
FR_MAINT = "Bonjour, nous avons besoin de maintenance pour notre site, marché public."


class Language(unittest.TestCase):
    def test_languages(self):
        for text, lang in [(FR_FULL, "fr"), (FR_VAGUE, "fr"), (EN_OFF, "en"), (ES, "es"), (DE, "de"), (NL, "nl")]:
            self.assertEqual(mc.guess_language(text), lang, text)

    def test_unknown(self):
        self.assertEqual(mc.guess_language("12345 !!!"), "unknown")


class Qa(unittest.TestCase):
    """Cases from the 4 Dec 2026 test drive."""
    def test_spanish_with_en_de(self):
        self.assertEqual(mc.guess_language(ES_B), "es")

    def test_client_asking_budget_is_not_a_budget(self):
        self.assertIn("budget", mc.find_gaps(ES_B))
        self.assertIn("budget", mc.find_gaps("Hello, what would your budget be for this project?"))
        self.assertNotIn("budget", mc.find_gaps("Our budget is limited. Can you help?"))

    def test_fee_avoidance_flag_and_gaps_skipped(self):
        res = mc.analyse(EN_FEES)
        self.assertTrue(any("outside Malt" in x for x in res["flags"]))
        self.assertEqual(res["missing"], [])

    def test_lang_override(self):
        self.assertEqual(mc.analyse(ES_B, lang="es")["language"], "es")


class Gaps(unittest.TestCase):
    def test_full_brief_has_no_gaps(self):
        self.assertEqual(mc.find_gaps(FR_FULL), [])

    def test_vague_brief_misses_everything(self):
        self.assertEqual(set(mc.find_gaps(FR_VAGUE)), set(mc.GAPS))

    def test_month_names_need_word_boundaries(self):
        # "maintenance" must not count as "mai", "marché" not as "march"
        self.assertIn("start date", mc.find_gaps(FR_MAINT))

    def test_other_languages(self):
        self.assertNotIn("budget", mc.find_gaps(ES))
        self.assertNotIn("remote or on-site", mc.find_gaps(ES))
        self.assertNotIn("start date", mc.find_gaps(DE))
        self.assertNotIn("remote or on-site", mc.find_gaps(DE))
        self.assertNotIn("duration or deadline", mc.find_gaps(NL))
        self.assertNotIn("remote or on-site", mc.find_gaps(NL))


class Flags(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(mc.find_flags(FR_FULL), [])

    def test_off_platform(self):
        f = mc.find_flags(EN_OFF)
        self.assertTrue(any("email" in x for x in f))
        self.assertTrue(any("phone" in x for x in f))
        self.assertTrue(any("outside Malt" in x for x in f))

    def test_scam(self):
        f = " | ".join(mc.find_flags(EN_SCAM))
        self.assertIn("cheque", f)
        self.assertIn("vendor", f)
        self.assertIn("chat app", f)

    def test_signal_processing_is_not_signal_app(self):
        self.assertEqual(mc.find_flags("We need help with signal processing in our project."), [])

    def test_malt_address_not_flagged(self):
        self.assertEqual(mc.find_flags("Write to support@malt.fr if needed."), [])


class Quote(unittest.TestCase):
    def test_maths(self):
        q = mc.quote(600, 15, 10)
        self.assertEqual(q["quote_total_excl_vat"], 9000)
        self.assertEqual(q["malt_fee"], 900)
        self.assertEqual(q["you_receive_excl_vat"], 8100)

    def test_bad_input(self):
        for args in [(0, 5, 10), (500, 0, 10), (500, 5, 100)]:
            with self.assertRaises(ValueError):
                mc.quote(*args)


class Cli(unittest.TestCase):
    def test_stdin_json(self):
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "malt_check.py"), "-", "--rate", "500",
                            "--days", "4", "--fee", "5", "--json"], input=EN_OFF, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('"you_receive_excl_vat": 1900.0', p.stdout)


if __name__ == "__main__":
    unittest.main()
