"""기능 1: exp import-lines 도 exp add 와 같은 기준으로 중복 의심 경고(규격 1-3 4번)."""

from helpers import NAMES, StoreCase
from moim.cli import main
from moim.common.store import Store
from moim.features import expenses

KIM, LEE, PARK = NAMES
WARNING = "같은 날짜·낸 사람·금액의 지출이 이미 있습니다(중복 의심): "


class DuplicateWarningsFunctionTests(StoreCase):
    def test_only_earlier_expenses_count(self):
        first, _ = expenses.add_expense(self.store, "2026-11-12", KIM, 3000, NAMES)
        second, _ = expenses.add_expense(self.store, "2026-11-12", KIM, 3000, NAMES)
        # 1번에는 나중에 들어온 2번을 경고하지 않고, 2번에는 1번을 경고한다
        self.assertEqual(expenses.duplicate_warnings(self.store, first), [])
        self.assertEqual(expenses.duplicate_warnings(self.store, second), [WARNING + "1번"])


class ImportLinesWarningTests(StoreCase):
    def setUp(self):
        super().setUp()
        self.store.save()
        self.file = self.path("지출목록.txt")

    def write(self, *lines):
        with open(self.file, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    def import_lines(self):
        output = []
        code = main(["--config", self.path("config.json"), "exp", "import-lines", self.file], output.append)
        return code, output

    def test_first_import_has_no_warning(self):
        self.write(f"2026-11-12,{KIM},3000,{KIM};{LEE},점심", f"2026-11-13,{LEE},4500,{KIM};{LEE},커피")
        self.assertEqual(self.import_lines(), (0, ["추가 2건, 오류 0줄"]))

    def test_same_file_twice_warns_every_line_but_adds(self):
        self.write(f"2026-11-12,{KIM},3000,{KIM};{LEE},점심", f"2026-11-13,{LEE},4500,{KIM};{LEE},커피")
        self.import_lines()
        code, output = self.import_lines()
        self.assertEqual(code, 0)
        self.assertEqual(output, ["추가 2건, 오류 0줄",
                                  f"경고: 3번 — {WARNING}1번",
                                  f"경고: 4번 — {WARNING}2번"])
        # 중복 의심만으로 등록을 막지 않는다(규격 1-3 4번)
        self.assertEqual(len(Store(self.store.path).load().data["expenses"]), 4)

    def test_duplicate_lines_in_one_file_and_errors(self):
        # 같은 파일 안의 같은 지출은 뒤의 줄만 경고, 오류 줄 안내가 먼저 나온다
        self.write(f"2026-11-12,{KIM},3000,{KIM};{LEE},점심",
                   f"2026-11-12,{KIM},0,{KIM},잘못된 금액",
                   f"2026-11-12,{KIM},\"3,000\",{PARK},다른 참여자")
        code, output = self.import_lines()
        self.assertEqual(code, 0)
        self.assertEqual(output, ["추가 2건, 오류 1줄",
                                  "2번째 줄: 금액은 1원 이상이어야 합니다",
                                  f"경고: 2번 — {WARNING}1번"])

    def test_deleted_expense_is_not_warned(self):
        expenses.add_expense(self.store, "2026-11-12", KIM, 3000, NAMES)
        expenses.delete_expense(self.store, 1)
        self.store.save()
        self.write(f"2026-11-12,{KIM},3000,{KIM};{LEE},점심")
        self.assertEqual(self.import_lines(), (0, ["추가 1건, 오류 0줄"]))
