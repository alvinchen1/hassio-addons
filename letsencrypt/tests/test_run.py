import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run


class CertificateOutputTests(unittest.TestCase):
    def test_configured_paths_are_resolved(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            working_dir = Path(temporary_directory)

            self.assertEqual(
                run.certificate_output_path(
                    "./ssl/homeassistant_domain.key",
                    working_dir / "share",
                    working_dir,
                ),
                working_dir / "ssl" / "homeassistant_domain.key",
            )
            self.assertEqual(
                run.certificate_output_path(
                    "/ssl/fullchain.pem", working_dir / "share", working_dir
                ),
                Path("/ssl/fullchain.pem").resolve(),
            )
            self.assertEqual(
                run.certificate_output_path(
                    "fullchain.pem",
                    working_dir / "custom-certs",
                    working_dir,
                ),
                working_dir / "custom-certs" / "fullchain.pem",
            )

    def test_copy_certificate_files_to_configured_paths(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            lineage = root / "lineage"
            ssl_dir = root / "ssl"
            lineage.mkdir()
            (lineage / "privkey.pem").write_text("private key", encoding="utf-8")
            (lineage / "fullchain.pem").write_text("certificate", encoding="utf-8")

            run.copy_certificate_files(
                lineage,
                "custom.key",
                "custom.crt",
                ssl_dir,
                root,
            )

            self.assertEqual(
                (ssl_dir / "custom.key").read_text(encoding="utf-8"),
                "private key",
            )
            self.assertEqual(
                (ssl_dir / "custom.crt").read_text(encoding="utf-8"),
                "certificate",
            )

    def test_find_certificate_lineage(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            live_dir = Path(temporary_directory)
            lineage = live_dir / "homeassistant.example.net"
            lineage.mkdir()
            (lineage / "privkey.pem").touch()
            (lineage / "fullchain.pem").touch()

            self.assertEqual(
                run.find_certificate_lineage(["homeassistant.example.net"], live_dir),
                lineage,
            )


if __name__ == "__main__":
    unittest.main()
