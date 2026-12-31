import unittest
from rank_context import predict
from audit_features import reference, NAMES


class FeatureChecks(unittest.TestCase):
    def test_feature_controls(self):
        for path, short, archive, server in [
            ("bit.ly/demo", 1, 0, 0),
            ("example.org/demo.ZIP?version=2", 0, 1, 0),
            ("example.org/demo.exe", 0, 1, 0),
            ("example.org/php", 0, 0, 0),
            ("example.org/demo.php", 0, 0, 1),
            ("example.org/demo.zip.txt", 0, 0, 0),
        ]:
            url = "https://" + path
            row = predict(url)
            values = row["features"]
            self.assertEqual(len(values), 55)
            for key, expected in zip(NAMES, reference(url)):
                self.assertAlmostEqual(values[key], expected, places=9, msg=key)
            self.assertEqual(values["Short link service"], short)
            self.assertEqual(values["Server-side file"], server)
            self.assertEqual(values["Executable or archive suffix"], archive)
            self.assertEqual(any("Verify the publisher" in f for f in row["flags"]), bool(archive))
            if archive:
                self.assertNotEqual(row["level"], "Low risk")
