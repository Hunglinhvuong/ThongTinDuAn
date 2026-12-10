import tempfile
import unittest
from pathlib import Path

import telegram_project_bot as bot


class ProjectLookupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.columns, cls.projects = bot.load_projects(
            Path(__file__).resolve().parent / "NAN_5G-P2_QuyHoachVatLy.csv"
        )

    def test_loads_all_rows_and_detail_columns(self) -> None:
        self.assertEqual(len(self.projects), 263)
        self.assertEqual(self.columns[0], "Sitename")
        self.assertEqual(self.columns[-1], "Note")
        self.assertEqual(len(self.columns), 15)
        self.assertIn("Lap CWDM?", self.columns)

    def test_search_is_case_insensitive_for_sitecode_and_sitename(self) -> None:
        self.assertEqual(bot.find_matches(self.projects, "nanlth01"), [0])
        self.assertEqual(len(bot.find_matches(self.projects, "NA_HNN_HUNG")), 12)
        self.assertEqual(bot.find_matches(self.projects, "not-a-site"), [])

    def test_keyboard_limits_results_and_adds_page_navigation(self) -> None:
        matches = bot.find_matches(self.projects, "NA_HNN_HUNG")
        keyboard = bot.build_results_keyboard(matches, self.projects, page=0)
        self.assertEqual(len(keyboard.inline_keyboard), 9)
        self.assertEqual(keyboard.inline_keyboard[-1][0].callback_data, "p:1")
        self.assertTrue(
            all(
                len(button.callback_data) < 64
                for row in keyboard.inline_keyboard
                for button in row
            )
        )

    def test_format_includes_every_detail_column(self) -> None:
        details = bot.format_project(self.projects[0], self.columns)
        for column in self.columns:
            self.assertIn(f"{column}:", details)
        self.assertIn("Lap CWDM?: Khong", details)

    def test_message_splitting_respects_telegram_limit_without_losing_text(self) -> None:
        text = "a" * 3900 + "\n" + "b" * 300
        chunks = bot.split_message(text)
        self.assertTrue(all(len(chunk) <= bot.TELEGRAM_MESSAGE_LIMIT for chunk in chunks))
        self.assertEqual("".join(chunks).replace("\n", ""), text.replace("\n", ""))

    def test_config_rejects_placeholder_and_invalid_group_id(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.env"
            for content in (
                "BOT_TOKEN=PASTE_YOUR_TELEGRAM_BOT_TOKEN_HERE\nGROUP_ID=-100123\n",
                "BOT_TOKEN=example-token\nGROUP_ID=not-a-number\n",
            ):
                config.write_text(content, encoding="utf-8")
                with self.subTest(content=content), self.assertRaises(ValueError):
                    bot.load_config(config)

    def test_csv_rejects_rows_with_extra_fields(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "malformed.csv"
            csv_path.write_text(
                "Sitename,Sitecode,Note\nSITE1,CODE1,ok,unexpected\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Dòng 2"):
                bot.load_projects(csv_path)

    def test_csv_rejects_rows_missing_lookup_keys(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "malformed.csv"
            csv_path.write_text(
                "Sitename,Sitecode,Note\n,CODE1,missing name\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "thiếu Sitename"):
                bot.load_projects(csv_path)


if __name__ == "__main__":
    unittest.main()
