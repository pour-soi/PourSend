import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app.dialogs import BatchEditDialog, ImportPreviewDialog, PasteListDialog, PersonDialog
from core.importing import preview_pasted_recipients


class GroupDialogTests(unittest.TestCase):
    groups = ["General", "F Cash"]
    labels = {"F Cash": "Female › Cash"}
    phone = "4155550111"
    existing = {"+14155550111": ["F Cash"]}

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_paste_preselects_current_group_and_updates_membership_preview(self):
        dialog = PasteListDialog(
            existing_numbers=self.existing, groups=self.groups,
            preferred_group="F Cash", group_labels=self.labels,
        )
        dialog.input.setPlainText(self.phone)
        dialog.refresh_preview()
        self.assertEqual(dialog.group_combo.currentText(), "Female › Cash")
        self.assertEqual(dialog.selected_group(), "F Cash")
        self.assertEqual(dialog.preview_rows[0].status, "Already in Group")
        self.assertFalse(dialog.rows_to_add())
        dialog.group_combo.setCurrentIndex(0)
        self.assertEqual(dialog.selected_group(), "General")
        self.assertEqual(dialog.rows_to_add()[0].status, "Added to Group")

    def test_file_import_refreshes_with_original_group_name(self):
        def preview(group):
            return preview_pasted_recipients(self.phone, self.existing, group)

        dialog = ImportPreviewDialog(
            rows=preview("General"), groups=self.groups, selected_group="General",
            refresh_rows=preview, group_labels=self.labels,
        )
        self.assertEqual(len(dialog.rows_to_add()), 1)
        dialog.group_combo.setCurrentText("Female › Cash")
        self.assertEqual(dialog.selected_group(), "F Cash")
        self.assertFalse(dialog.rows_to_add())

    def test_editors_show_paths_but_keep_memberships_and_notes(self):
        dialog = PersonDialog(
            phone=self.phone, groups=self.groups, selected_group="F Cash",
            notes="Call later", group_labels=self.labels,
        )
        self.assertEqual(dialog.group_list.selectedItems()[0].text(), "Female › Cash")
        self.assertEqual(dialog.values(), (self.phone, ["F Cash"], "Call later"))
        batch = BatchEditDialog(groups=self.groups, group_labels=self.labels)
        batch.change_group.setChecked(True)
        batch.group_combo.setCurrentText("Female › Cash")
        self.assertEqual(batch.values(), ("F Cash", None))

    def test_paste_without_labels_or_preference_keeps_first_group(self):
        dialog = PasteListDialog(groups=self.groups)
        self.assertEqual(dialog.selected_group(), "General")
