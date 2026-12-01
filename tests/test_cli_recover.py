"""통합 실행: 자료 파일이 깨졌을 때 최근 정상 백업으로 복구하고 안내한다(규약 7절)."""

import glob
import json
import os
import shutil
import tempfile
import unittest

from moim.cli import main
from moim.common.store import Store


class CLIRecoverTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.config = os.path.join(self.dir, "config.json")
        self.data = os.path.join(self.dir, "data.json")
        with open(self.config, "w", encoding="utf-8") as f:
            json.dump({"log_dir": None}, f)
        self.output = []

    def moim(self, *args):
        self.output.clear()
        return main(["--config", self.config, *args], self.output.append)

    def break_data(self, text="{ 깨진 자료"):
        with open(self.data, "w", encoding="utf-8") as f:
            f.write(text)

    def members(self):
        return [m["name"] for m in Store(self.data).load().data["members"]]

    def test_recovers_from_latest_backup_and_runs_command(self):
        # 두 번 저장하면 backup 에 첫 저장 결과(김민수만)가 남는다
        self.assertEqual(self.moim("member", "add", "김민수", "--joined", "2026-09-01"), 0)
        self.assertEqual(self.moim("member", "add", "이서연", "--joined", "2026-09-01"), 0)
        self.break_data()
        self.assertEqual(self.moim("member", "list"), 0)
        latest = sorted(glob.glob(os.path.join(self.dir, "backup", "data.json-*.json")))[-1]
        self.assertEqual(self.output[0], f"안내: 자료 파일이 깨져 최근 정상 백업으로 복구했습니다: {latest}")
        # 마지막 저장 한 번(이서연 추가)은 백업에 없으므로 빠질 수 있다고 알린다
        self.assertEqual(self.output[1], "안내: 복구한 자료는 마지막 정상 백업 시점 기준이라, "
                                         "그 뒤 마지막으로 저장한 변경은 빠졌을 수 있습니다")
        self.assertIn("data.json.broken-", self.output[2])
        self.assertIn("빠진 내용은 거기서 확인하십시오", self.output[2])
        self.assertIn("김민수", self.output[3])
        self.assertNotIn("이서연", self.output[3])
        # 복구한 자료가 자료 파일에 들어가고, 깨진 원본은 옆에 보관된다
        self.assertEqual(self.members(), ["김민수"])
        broken = glob.glob(os.path.join(self.dir, "data.json.broken-*"))
        self.assertEqual(len(broken), 1)
        with open(broken[0], encoding="utf-8") as f:
            self.assertEqual(f.read(), "{ 깨진 자료")

    def test_wrong_shape_is_also_recovered(self):
        # JSON 이지만 members·expenses 가 없는 자료(Store._check_shape 가 거부)
        self.moim("member", "add", "김민수", "--joined", "2026-09-01")
        self.moim("member", "add", "이서연", "--joined", "2026-09-01")
        self.break_data("[]")
        self.assertEqual(self.moim("member", "list"), 0)
        self.assertTrue(self.output[0].startswith("안내: 자료 파일이 깨져"))

    def test_no_backup_reports_one_line_and_keeps_file(self):
        self.break_data()
        self.assertEqual(self.moim("member", "list"), 1)
        self.assertEqual(len(self.output), 1)
        # 이유는 JSON 내부 영어 문구 대신 한국어 한 줄
        self.assertEqual(self.output[0],
                         f"오류: 자료 파일이 깨졌고 복구할 수 있는 정상 백업이 없습니다: {self.data} "
                         "(JSON 형식이 아닙니다: 1번째 줄)")
        with open(self.data, encoding="utf-8") as f:
            self.assertEqual(f.read(), "{ 깨진 자료")

    def test_uses_backup_dir_from_config(self):
        # 설정의 backup_dir(설정 파일 폴더 기준, 규격 8절)에 백업하고, 거기서 복구한다
        with open(self.config, "w", encoding="utf-8") as f:
            json.dump({"log_dir": None, "backup_dir": "보관"}, f, ensure_ascii=False)
        self.moim("member", "add", "김민수", "--joined", "2026-09-01")
        self.moim("member", "add", "이서연", "--joined", "2026-09-01")
        self.assertEqual(len(glob.glob(os.path.join(self.dir, "보관", "data.json-*.json"))), 1)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "backup")))
        self.break_data()
        self.assertEqual(self.moim("member", "list"), 0)
        self.assertIn(os.path.join(self.dir, "보관"), self.output[0])

    def test_healthy_file_prints_no_notice(self):
        self.moim("member", "add", "김민수", "--joined", "2026-09-01")
        self.assertEqual(self.moim("member", "list"), 0)
        self.assertFalse(any(line.startswith("안내:") for line in self.output))


if __name__ == "__main__":
    unittest.main()
