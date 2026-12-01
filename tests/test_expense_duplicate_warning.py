"""기능 1: 지출 추가의 중복 의심 경고(규격 1-3 4번)."""

from helpers import NAMES, StoreCase
from moim.cli import main
from moim.common.store import Store
from moim.features import expenses

KIM, LEE, PARK = NAMES
WARNING = "같은 날짜·낸 사람·금액의 지출이 이미 있습니다(중복 의심): "


class DuplicateWarningTests(StoreCase):
    def add(self, date="2026-11-12", payer=KIM, amount=3000, members=NAMES, **kw):
        return expenses.add_expense(self.store, date, payer, amount, members, **kw)

    def test_first_expense_has_no_warning(self):
        _, warnings = self.add()
        self.assertEqual(warnings, [])

    def test_same_date_payer_amount_warns_but_still_adds(self):
        self.add(memo="점심")
        expense, warnings = self.add(memo="저녁", members=[KIM, LEE])
        self.assertEqual(warnings, [WARNING + "1번"])
        # 중복 의심만으로 등록을 막지 않는다(규격 1-3 4번)
        self.assertEqual(expense["id"], 2)
        self.assertEqual([e["id"] for e in self.store.data["expenses"]], [1, 2])

    def test_compares_normalized_amount(self):
        # 금액은 money.to_won 으로 정규화한 값끼리 비교한다(규약 1절)
        self.add(amount=3000)
        _, warnings = self.add(amount="3,000원")
        self.assertEqual(warnings, [WARNING + "1번"])

    def test_lists_every_earlier_duplicate_in_id_order(self):
        self.add()
        self.add()
        _, warnings = self.add()
        self.assertEqual(warnings, [WARNING + "1번, 2번"])

    def test_different_date_payer_or_amount_does_not_warn(self):
        self.add()
        for kw in ({"date": "2026-11-13"}, {"payer": LEE}, {"amount": 3001}):
            with self.subTest(**{k: str(v) for k, v in kw.items()}):
                _, warnings = self.add(**kw)
                self.assertEqual(warnings, [])

    def test_deleted_expense_is_not_a_duplicate(self):
        first, _ = self.add()
        expenses.delete_expense(self.store, first["id"])
        _, warnings = self.add()
        self.assertEqual(warnings, [])

    def test_rejected_expense_adds_nothing(self):
        # 검사에 실패하면 경고도 없이 ValueError, 자료는 그대로(번호도 쓰지 않음)
        self.add()
        with self.assertRaisesRegex(ValueError, "1원 이상"):
            self.add(amount=0)
        self.assertEqual(len(self.store.data["expenses"]), 1)
        self.assertEqual(self.store.data["next_id"], 2)


class DuplicateWarningCommandTests(StoreCase):
    def setUp(self):
        super().setUp()
        self.store.save()

    def exp_add(self, memo):
        output = []
        code = main(["--config", self.path("config.json"), "exp", "add", "--date", "2026-11-12",
                     "--payer", KIM, "--amount", "3,000", "--members", ";".join(NAMES), "--memo", memo],
                    output.append)
        return code, output

    def test_command_prints_warning_and_saves(self):
        self.assertEqual(self.exp_add("점심"), (0, ["1번 지출을 추가했습니다."]))
        self.assertEqual(self.exp_add("점심"),
                         (0, ["2번 지출을 추가했습니다.", "경고: " + WARNING + "1번"]))
        saved = Store(self.store.path).load()
        self.assertEqual([e["id"] for e in saved.data["expenses"]], [1, 2])
