"""전체 자료 백업 및 복원 테스트."""


import json
import tempfile
import unittest
from pathlib import Path

from moim.common.store import Store
from moim.features.transfer_io import backup_all, restore_all


class BackupRestoreTests(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_backup_and_restore_all(self):
        store = Store(self.root / "data.json")
        store.data["members"] = [
            {"name": "철수", "joined": "2026-01-01", "left": None}
        ]
        store.data["expenses"] = [
            {
                "id": 1,
                "date": "2026-11-19",
                "payer": "철수",
                "amount": 1000,
                "members": ["철수"],
                "deleted": False,
            }
        ]
        store.data["next_id"] = 2
        expected = json.loads(json.dumps(store.data))

        backup_path = self.root / "backup" / "all.json"
        backup_all(store, backup_path)

        store.data["members"] = []
        store.data["expenses"] = []
        store.data["next_id"] = 1

        restore_all(store, backup_path)
        self.assertEqual(store.data, expected)

    def test_restore_all_invalid_backup(self):
        store = Store(self.root / "data.json")
        path = self.root / "invalid.json"
        path.write_text("[]", encoding="utf-8")

        with self.assertRaises(ValueError):
            restore_all(store, path)

    def test_restore_all_rejects_invalid_json_with_clear_message(self):
        store = Store(self.root / "data.json")
        path = self.root / "invalid.json"
        path.write_text("not json", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "^JSON 백업 파일이 아닙니다$"):
            restore_all(store, path)

    def test_restore_all_rejects_cp949_file_with_clear_message(self):
        store = Store(self.root / "data.json")
        path = self.root / "cp949.json"
        content = "한글 백업 파일".encode("cp949")
        with self.assertRaises(UnicodeDecodeError):
            content.decode("utf-8")
        path.write_bytes(content)

        with self.assertRaisesRegex(ValueError, "^JSON 백업 파일이 아닙니다$"):
            restore_all(store, path)

    def test_restore_all_accepts_utf8_bom_backup(self):
        source = Store(self.root / "source.json")
        backup_path = self.root / "bom_backup.json"

        backup_all(source, backup_path)
        expected = json.loads(json.dumps(source.data))

        backup_path.write_bytes(
            b"\xef\xbb\xbf" + backup_path.read_bytes()
        )

        target = Store(self.root / "target.json")
        restore_all(target, backup_path)

        self.assertEqual(target.data, expected)

    def test_restore_all_rejects_directory_path_with_clear_message(self):
        store = Store(self.root / "data.json")
        path = self.root / "folder"
        path.mkdir()

        with self.assertRaisesRegex(
            ValueError,
            "^JSON 백업 파일을 읽을 수 없습니다$",
        ):
            restore_all(store, path)


if __name__ == "__main__":
    unittest.main()
