from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase, skipIf
try:
    from evaluate_external import study
except ModuleNotFoundError:
    study = None

@skipIf(study is None, "Install requirements-study.txt for external evaluation tests")
class ExternalEvaluationTests(TestCase):
    def test_matching_cohort_and_partial_coverage(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"plain.html").write_text("<h1>Library</h1>")
            (root/"form.html").write_text('<form method="post" action="https://elsewhere.invalid"><input type="password"></form>')
            (root/"partial.html").write_text("<script>1</script>")
            labels=root/"labels.csv"
            labels.write_text("url,label,source,html_file\nhttps://example.org/library,benign,synthetic,plain.html\nhttps://example.org/form,phishing,synthetic,form.html\nhttps://example.org/script,benign,synthetic,partial.html\n")
            d=study(labels,root)
            self.assertEqual(d["urlOnly"]["n"],3)
            self.assertEqual(d["htmlComparison"]["fullyInspected"],2)
            self.assertEqual(d["htmlComparison"]["notFullyInspected"],{"partial":1})
            self.assertEqual(d["htmlComparison"]["combinedHighRisk"]["tp"],1)
            self.assertNotIn("example.org",str(d))

    def test_screening_context(self):
        with TemporaryDirectory() as tmp:
            labels = Path(tmp)/"labels.csv"
            labels.write_text("url,label,source,expected_domain\nhttps://amazon.in/,benign,fixture,example.org\n")
            row = study(labels)["records"][0]
            self.assertLess(row["urlScore"], row["baseScore"])
            self.assertNotEqual(row["urlGuidance"], "Low risk")
