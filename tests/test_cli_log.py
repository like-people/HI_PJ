"""통합 실행: 명령 결과와 오류를 날짜별 로그 파일에 남긴다(규격 7절 로그)."""

import json
import os
import re
import shutil
import tempfile
import unittest
from datetime import datetime

from moim.cli import main

LINE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} (.+)$")


class CLILogTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.config = os.path.join(self.dir, "config.json")
        self.output = []

    def write_config(self, **items):
        with open(self.config, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False)

    def moim(self, *args):
        self.output.clear()
        return main(["--config", self.config, *args], self.output.append)

    def log_lines(self, log_dir=None):
        path = os.path.join(log_dir or os.path.join(self.dir, "logs"),
                            datetime.now().strftime("%Y-%m-%d") + ".log")
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        for line in lines:
            self.assertRegex(line, LINE)   # YYYY-MM-DD HH:MM:SS 메시지
        return [LINE.match(line).group(1) for line in lines]

    def test_success_and_error_are_logged(self):
        self.assertEqual(self.moim("member", "add", "김민수", "--joined", "2026-09-01"), 0)
        self.assertEqual(self.moim("exp", "delete", "99"), 1)
        self.assertEqual(self.output, ["오류: 99번 지출이 없습니다"])
        self.assertEqual(self.log_lines(), ["member add 완료", "exp delete 오류: 99번 지출이 없습니다"])

    def test_log_dir_is_relative_to_config_folder(self):
        # 설정 파일이 다른 폴더에 있어도 그 폴더 기준 log_dir 에 남는다(config.PATH_KEYS)
        self.write_config(log_dir="기록")
        cwd = os.getcwd()
        os.chdir(tempfile.gettempdir())
        self.addCleanup(os.chdir, cwd)
        self.assertEqual(self.moim("member", "list"), 0)
        self.assertEqual(self.log_lines(os.path.join(self.dir, "기록")), ["member list 완료"])

    def test_null_log_dir_writes_nothing(self):
        self.write_config(log_dir=None)
        self.assertEqual(self.moim("member", "list"), 0)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "logs")))

    def test_log_file_is_closed_after_each_run(self):
        self.assertEqual(self.moim("member", "list"), 0)
        # 열린 채로 두면 Windows 에서 지울 수 없다
        shutil.rmtree(os.path.join(self.dir, "logs"))
        self.assertEqual(self.moim("member", "list"), 0)
        self.assertEqual(self.log_lines(), ["member list 완료"])

    def test_unusable_log_dir_does_not_stop_command(self):
        with open(os.path.join(self.dir, "logs"), "w", encoding="utf-8") as f:
            f.write("폴더가 아닌 파일")
        self.assertEqual(self.moim("member", "add", "김민수", "--joined", "2026-09-01"), 0)
        self.assertEqual(self.output, ["회원을 추가했습니다: 김민수 (가입일 2026-09-01)"])

    def test_init_does_not_create_log(self):
        self.assertEqual(self.moim("init"), 0)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "logs")))


if __name__ == "__main__":
    unittest.main()
