import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.storage import APP_FOLDER, load_recipient_data, make_saved_data, parse_saved_settings, save_recipient_data


class StorageTests(unittest.TestCase):
    def test_primary_data_folder_uses_poursend_branding(self):
        self.assertEqual(APP_FOLDER, "poursend_data")

    def test_window_geometry_setting_round_trips(self):
        settings = {
            "phone_format": "dashes",
            "window_geometry": {"x": 10, "y": 20, "width": 720, "height": 480, "maximized": False},
        }

        saved = make_saved_data([], [], settings)
        parsed = parse_saved_settings(saved)

        self.assertEqual(parsed["window_geometry"], settings["window_geometry"])

    def test_invalid_window_geometry_setting_is_ignored(self):
        parsed = parse_saved_settings({"settings": {"phone_format": "dashes", "window_geometry": "not geometry"}})

        self.assertNotIn("window_geometry", parsed)

    def test_group_selections_round_trip_and_normalize_phone_identities(self):
        settings = {
            "group_selections": {
                "Caregivers": ["(415) 111-1111", "+14151111111", "+16282222222"],
                "Follow-up": ["+17073333333"],
            }
        }

        saved = make_saved_data([], ["Caregivers", "Follow-up"], settings)
        parsed = parse_saved_settings(saved)

        self.assertEqual(
            parsed["group_selections"],
            {
                "Caregivers": ["+14151111111", "+16282222222"],
                "Follow-up": ["+17073333333"],
            },
        )

    def test_invalid_group_selection_settings_are_ignored(self):
        parsed = parse_saved_settings({"settings": {"group_selections": ["not", "a", "mapping"]}})

        self.assertNotIn("group_selections", parsed)

    def test_missing_data_file_is_created_with_empty_database(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / APP_FOLDER / "recipients.json"
            path.parent.mkdir()

            with patch("app.storage.data_path", return_value=path):
                recipients, groups, settings, error = load_recipient_data()

            self.assertIsNone(error)
            self.assertEqual(recipients, [])
            self.assertIn("Default", groups)
            self.assertEqual(settings["phone_format"], "e164")
            self.assertTrue(path.exists())

            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["recipients"], [])
            self.assertEqual(saved["settings"]["phone_format"], "e164")
            self.assertTrue(saved["settings"]["poursend_groups_prepared"])
            self.assertIn("FCash", saved["groups"])
            self.assertIn("MCash", saved["groups"])
            self.assertEqual(list(path.parent.iterdir()), [path])

    def legacy_data(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "recipients.json"
        patcher = patch("app.storage.data_path", return_value=path)
        patcher.start()
        self.addCleanup(patcher.stop)
        data = {
            "groups": ["Female", "Male", "FCash", "Friends"],
            "recipients": [{
                "phone": "+14155550111", "groups": ["FCash", "Friends"],
                "notes": "明天", "selected": True,
            }],
            "settings": {
                "copy_format": "digits", "copy_scope": "selection",
                "group_selections": {"FCash": ["+14155550111"]},
            },
        }
        original = (json.dumps(data, ensure_ascii=False) + "\r\n").encode("utf-8")
        path.write_bytes(original)
        return path, original, path.with_suffix(".before-groups.json")

    def test_group_migration_preserves_original_and_is_applied_once(self):
        path, original, backup = self.legacy_data()
        self.assertIsNone(load_recipient_data()[3])
        self.assertEqual(backup.read_bytes(), original)
        migrated = path.read_bytes()
        with patch("app.storage.os.replace", side_effect=AssertionError("Unexpected rewrite")):
            recipients, groups, settings, warning = load_recipient_data()
        self.assertIsNone(warning)
        self.assertEqual(backup.read_bytes(), original)
        self.assertEqual(path.read_bytes(), migrated)
        self.assertIn("MCash", groups)
        self.assertTrue(settings["poursend_groups_prepared"])
        self.assertEqual(settings["copy_scope"], "selection")
        self.assertEqual(settings["copy_format"], "digits")
        self.assertEqual(settings["group_selections"], {"FCash": ["+14155550111"]})
        self.assertEqual(recipients[0]["notes"], "明天")
        self.assertTrue(recipients[0]["selected"])
        self.assertCountEqual(recipients[0]["groups"], ["FCash", "Friends"])

    def test_backup_conflict_preserves_both_files_and_blocks_autosave(self):
        path, original, backup = self.legacy_data()
        backup.write_bytes(b"earlier backup")
        recipients, groups, settings, warning = load_recipient_data()
        self.assertIn("Saving is disabled", warning)
        self.assertNotIn("MCash", groups)
        self.assertNotIn("poursend_groups_prepared", settings)
        self.assertTrue(save_recipient_data(recipients, groups, settings))
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(backup.read_bytes(), b"earlier backup")

    def test_unreadable_data_blocks_autosave_until_backup_restore(self):
        path, _, backup = self.legacy_data()
        for original in (b"{", b"\xff", b"null", b"{}", b'{"recipients":null}', b"[42]"):
            with self.subTest(original=original):
                path.write_bytes(original)
                recipients, groups, settings, warning = load_recipient_data()
                self.assertIn("Import Backup", warning)
                self.assertEqual(save_recipient_data(recipients, groups, settings), warning)
                self.assertEqual(path.read_bytes(), original)
                self.assertFalse(backup.exists())

        restored = parse_saved_settings({"settings": {"copy_scope": "selection"}})
        self.assertIsNone(save_recipient_data([], ["Restored"], restored))
        self.assertIn("Restored", load_recipient_data()[1])

    def test_failed_replace_preserves_original_and_allows_retry(self):
        path, original, backup = self.legacy_data()
        with patch("app.storage.os.replace", side_effect=PermissionError("locked")):
            _, groups, _, warning = load_recipient_data()
        self.assertIn("locked", warning)
        self.assertNotIn("MCash", groups)
        self.assertEqual(path.read_bytes(), original)
        self.assertCountEqual(path.parent.iterdir(), [path, backup])
        self.assertIsNone(load_recipient_data()[3])
        self.assertEqual(backup.read_bytes(), original)
        self.assertNotEqual(path.read_bytes(), original)

    def test_loading_duplicate_legacy_groups_repairs_names_and_returns_warning(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "recipients.json"
            path.write_text(
                json.dumps(
                    {
                        "groups": ["Clients", " clients "],
                        "recipients": [
                            {"phone": "+14151111111", "groups": ["Clients"]},
                            {"phone": "+16282222222", "groups": [" clients "]},
                        ],
                    }
                ),
                encoding="utf-8",
            )

            with patch("app.storage.data_path", return_value=path):
                recipients, groups, _settings, warning = load_recipient_data()

            self.assertEqual(groups, ["Default", "Clients", "clients (2)"])
            self.assertEqual(recipients[1]["groups"], ["clients (2)"])
            self.assertIn('Group "clients" was renamed to "clients (2)"', warning)


if __name__ == "__main__":
    unittest.main()
