import unittest

from services.extractors import direct_link_candidates
from services.extractors.protected import protected_platform_message
from services.finder import extract_page_title, extract_pdf_candidates


class ExtractorTests(unittest.TestCase):
    def test_google_drive_share_link_candidates(self) -> None:
        candidates = direct_link_candidates("https://drive.google.com/file/d/abc123/view?usp=sharing")

        self.assertIn("https://drive.google.com/uc?export=download&id=abc123", candidates)

    def test_dropbox_share_link_candidate(self) -> None:
        candidates = direct_link_candidates("https://www.dropbox.com/s/example/file.pdf?dl=0")

        self.assertEqual(["https://www.dropbox.com/s/example/file.pdf?dl=1"], candidates)

    def test_github_blob_link_candidate(self) -> None:
        candidates = direct_link_candidates("https://github.com/user/repo/blob/main/docs/file.pdf")

        self.assertEqual(["https://raw.githubusercontent.com/user/repo/main/docs/file.pdf"], candidates)

    def test_selfstudys_hidden_sitepdf_source(self) -> None:
        html = '<html><body><div class="PDFFlip" source="https://www.selfstudys.com/sitepdfs/abc123"></div></body></html>'

        candidates = extract_pdf_candidates(html, "https://www.selfstudys.com/books/example/1")

        self.assertEqual("https://www.selfstudys.com/sitepdfs/abc123", candidates[0].url)

    def test_scribd_protected_message(self) -> None:
        html = "<html><body>Download as PDF Sign in Available formats</body></html>"

        message = protected_platform_message("https://www.scribd.com/document/123/test", html)

        self.assertIsNotNone(message)
        self.assertIn("Scribd", message)
        self.assertIn("login", message.lower())

    def test_extract_page_title_cleans_scribd_suffix(self) -> None:
        html = "<html><head><title>Class Notes Development | PDF | Scribd</title></head></html>"

        self.assertEqual("Class Notes Development", extract_page_title(html))


if __name__ == "__main__":
    unittest.main()
