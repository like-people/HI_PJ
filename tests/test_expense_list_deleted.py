"""기능 1: 삭제한 지출도 함께 보는 목록(exp list --all, 규약 6-1)."""

from unittest.mock import patch

from helpers import NAMES, StoreCase
from moim.cli import main
from moim.common.store import Store
from moim.features import expenses

KIM, LEE, PARK = NAMES


class ListDeletedCommandTests(StoreCase):
    def setUp(self):
        super().setUp()
        expenses.add_expense(self.store, "2026-11-20", KIM, 3000, NAMES, memo="점심")
        expenses.add_expense(self.store, "2026-11-05", LEE, 6000, NAMES, memo="택시")
        expenses.add_expense(self.store, "2026-11-12", PARK, 2400, NAMES, memo="간식")
        expenses.delete_expense(self.store, 2)
        self.store.save()

    def exp_list(self, *args):
        output = []
        code = main(["--config", self.path("config.json"), "exp", "list", *args], output.append)
        return code, output

    @staticmethod
    def rows(text):
        """표의 본문 줄(머리글·구분선 제외)을 칸 목록으로."""
        return [line.split() for line in text.splitlines()[2:]]

    def test_default_hides_deleted(self):
        code, output = self.exp_list()
        self.assertEqual(code, 0)
        self.assertNotIn("상태", output[0])
        self.assertEqual([r[0] for r in self.rows(output[0])], ["1", "3"])

    def test_all_shows_deleted_with_status(self):
        code, output = self.exp_list("--all")
        self.assertEqual(code, 0)
        self.assertEqual(output[0].splitlines()[0].split()[-1], "상태")
        self.assertEqual(self.rows(output[0]), [
            ["1", "2026-11-20", KIM, "3,000", "미분류", ";".join(NAMES), "점심"],
            ["2", "2026-11-05", LEE, "6,000", "미분류", ";".join(NAMES), "택시", "삭제"],
            ["3", "2026-11-12", PARK, "2,400", "미분류", ";".join(NAMES), "간식"],
        ])

    def test_all_with_date_order(self):
        _, output = self.exp_list("--all", "--order", "date")
        self.assertEqual([r[0] for r in self.rows(output[0])], ["2", "3", "1"])

    def test_all_does_not_save(self):
        with patch.object(Store, "save", side_effect=AssertionError("조회 중 저장")):
            self.assertEqual(self.exp_list("--all")[0], 0)

    def test_all_when_nothing_recorded(self):
        self.store.data["expenses"].clear()
        self.store.save()
        self.assertEqual(self.exp_list("--all"), (0, ["등록된 지출이 없습니다."]))
