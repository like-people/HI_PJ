"""명령 묶음 `budget suggest` CLI 테스트. 담당: 기능 5(이정배)."""

import unittest

from helpers import NAMES, StoreCase
from moim import cli

KIM, LEE, PARK = NAMES


class TestBudgetSuggestCommand(StoreCase):
    def _add_expense(self, date, amount):
        self.store.data["expenses"].append({
            "id": self.store.new_id(),
            "date": date,
            "payer": KIM,
            "amount": amount,
            "members": [KIM, LEE, PARK],
            "category": "식비",
            "memo": "",
            "deleted": False,
        })

    def _run(self, *argv):
        args = cli.build_parser().parse_args(list(argv))
        lines = []
        changed = cli.run(args, self.cfg, self.store, out=lines.append)
        return changed, "\n".join(lines)

    def test_suggest_output_rounds_up(self):
        self._add_expense("2026-09-10", 30000)
        self._add_expense("2026-10-10", 30000)
        self._add_expense("2026-11-10", 30001)
        changed, text = self._run("budget", "suggest", "--month", "2026-11")
        self.assertFalse(changed)
        self.assertIn("2026-11", text)
        self.assertIn("31,000원", text)

    def test_suggest_zero_spending(self):
        changed, text = self._run("budget", "suggest", "--month", "2026-11")
        self.assertFalse(changed)
        self.assertIn("0원", text)


if __name__ == "__main__":
    unittest.main()