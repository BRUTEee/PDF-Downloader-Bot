import asyncio
import unittest
from types import SimpleNamespace

import handlers.message as message_module


class DummyMessage:
    def __init__(self, text: str) -> None:
        self.text = text
        self.replies: list[str] = []
        self.deleted = False

    async def reply_text(self, text: str):
        self.replies.append(text)
        return self

    async def edit_text(self, text: str):
        self.replies.append(text)

    async def delete(self):
        self.deleted = True

    async def reply_document(self, **kwargs):
        self.replies.append("document")


class DummyUpdate:
    def __init__(self, text: str) -> None:
        self.message = DummyMessage(text)


class MessageInterruptHandlingTests(unittest.TestCase):
    def test_extract_first_url_from_text(self) -> None:
        self.assertEqual(
            "https://example.com/file.pdf",
            message_module.extract_first_url("download this https://example.com/file.pdf, please"),
        )

    def test_keyboardinterrupt_does_not_escape_handler(self) -> None:
        update = DummyUpdate("https://example.com/doc")
        original_find_pdf_url = message_module.find_pdf_url

        async def raise_interrupt(url: str):
            raise KeyboardInterrupt

        message_module.find_pdf_url = raise_interrupt
        try:
            asyncio.run(message_module.handle_message(update, SimpleNamespace()))
        finally:
            message_module.find_pdf_url = original_find_pdf_url

        self.assertIn("Looking for a PDF on that page...", update.message.replies)


if __name__ == "__main__":
    unittest.main()
