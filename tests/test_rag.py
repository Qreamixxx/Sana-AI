import shutil, tempfile, unittest
from pathlib import Path
from sana import rag

KK = "Пайыз дегеніміз - санның жүзден бір бөлігі. Санның p пайызын табу үшін санды p-ға көбейтіп, 100-ге бөлеміз.\n"
RU = "Площадь прямоугольника равна произведению длины на ширину. Площадь сложной фигуры находят разбиением на прямоугольники.\n"
EN = "Average speed for a round trip is total distance divided by total time, not the average of the two speeds.\n"


def fake_embed(texts):
    # deterministic bag-of-letters vectors: same words -> similar vectors
    out = []
    for t in texts:
        v = [0.0] * 64
        for w in rag.tokenize(t):
            v[hash(w) % 64] += 1.0
        out.append(v)
    return out


class RagTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "books").mkdir()
        (self.tmp / "books" / "kk.txt").write_text(KK * 3, "utf-8")
        (self.tmp / "books" / "ru.txt").write_text(RU * 3, "utf-8")
        (self.tmp / "books" / "en.txt").write_text(EN * 3, "utf-8")
        (self.tmp / "books" / "README.txt").write_text("ignore me", "utf-8")
        self.lib = rag.Library("t", self.tmp / "books", self.tmp / "idx.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_epub_is_indexed(self):
        import zipfile
        with zipfile.ZipFile(self.tmp / "books" / "alg7.epub", "w") as z:
            z.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="c.opf"/></rootfiles></container>')
            z.writestr("c.opf", '<package xmlns="http://www.idpf.org/2007/opf"><manifest><item id="a" href="ch1.xhtml"/></manifest><spine><itemref idref="a"/></spine></package>')
            z.writestr("ch1.xhtml", "<html><body><h1>Алгебра</h1><p>" + "Квадрат теңдеуінің дискриминанты формула бойынша табылады. " * 4 + "</p></body></html>")
        self.lib.sync()
        b = next(x for x in self.lib.summary() if x["file"] == "alg7.epub")
        self.assertEqual(b["status"], "ready")
        self.assertEqual(self.lib.search("квадрат теңдеуінің дискриминанты", 3)[0][1]["b"], "alg7.epub")

    def test_keyword_search_three_languages(self):
        self.lib.sync()
        self.assertEqual(sorted(b["file"] for b in self.lib.summary()), ["en.txt", "kk.txt", "ru.txt"])
        for q, f in (("санның пайызын табу", "kk.txt"), ("площадь прямоугольника", "ru.txt"), ("average speed round trip", "en.txt")):
            hits = self.lib.search(q, 3)
            self.assertTrue(hits, q)
            self.assertEqual(hits[0][1]["b"], f, q)

    def test_vector_path_and_persistence(self):
        self.lib.sync(fake_embed, "fake")
        self.assertTrue(self.lib.has_vectors())
        hits = self.lib.search("площадь фигуры", 3, qvec=fake_embed(["площадь фигуры"])[0])
        self.assertEqual(hits[0][1]["b"], "ru.txt")
        lib2 = rag.Library("t", self.tmp / "books", self.tmp / "idx.json")
        self.assertTrue(lib2.has_vectors())
        self.assertFalse(lib2.needs_sync(True))

    def test_deleted_book_removed(self):
        self.lib.sync()
        (self.tmp / "books" / "en.txt").unlink()
        self.lib.sync()
        self.assertEqual(self.lib.search("average speed round trip", 3), [])

    def test_extractor_crash_is_contained(self):
        (self.tmp / "books" / "bad.pdf").write_bytes(b"%PDF-1.4 garbage")
        self.lib.sync()
        bad = [b for b in self.lib.summary() if b["file"] == "bad.pdf"][0]
        self.assertEqual(bad["status"], "error")
        self.assertTrue(self.lib.search("площадь", 1))   # other books still fine

    def test_unrelated_query_returns_nothing(self):
        self.lib.sync()
        self.assertEqual(self.lib.search("quantum chromodynamics lagrangian", 3), [])


if __name__ == "__main__":
    unittest.main()
