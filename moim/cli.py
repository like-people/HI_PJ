"""통합 실행 틀(최소판). 팀 공동 작업 "통합 실행" 담당이 완성한다.

지금 하는 일: 명령 묶음(moim/commands/*.py)을 붙이고, 설정을 읽고, 자료를 읽어 실행한 뒤 바뀌었으면 저장한다.
더할 일: init(기본 설정 파일 만들기), 오류를 "오류: 이유" 한 줄로 안내하고 종료 코드 1 돌려주기,
로그 남기기, 자료 파일이 깨졌을 때 복구 안내.
"""

import argparse
import os
import pathlib

from .commands import budget, categorize, expenses, members, report, settle, transfer_io
from .common import config as cfgmod
from .common.log import get_logger
from .common.store import Store

COMMANDS = [members, expenses, categorize, report, settle, budget, transfer_io]


def period_args(sp):
    sp.add_argument("--month", help="YYYY-MM")
    sp.add_argument("--start", help="YYYY-MM-DD")
    sp.add_argument("--end", help="YYYY-MM-DD")


def build_parser():
    p = argparse.ArgumentParser(prog="moim", description="모임 회비·지출 정산 도구")
    p.add_argument("--config", default="config.json", help="설정 파일 경로")
    sub = p.add_subparsers(dest="group", required=True)
    sub.add_parser("init", help="기본 설정 파일 만들기(--config 경로, 이미 있으면 오류)")
    for mod in COMMANDS:
        mod.add_parser(sub, period_args)
    return p


def run(args, cfg, store, out=print):
    for mod in COMMANDS:
        if mod.GROUP == args.group:
            return mod.run(getattr(args, "cmd", None), args, cfg, store, out)
    raise ValueError(f"모르는 명령입니다: {args.group}")


def _command_name(args):
    """로그에 남길 명령 이름. 예: 'exp add'"""
    return " ".join(part for part in (args.group, getattr(args, "cmd", None)) if part)


def _open_logger(log_dir):
    """설정의 log_dir 로 날짜별 로거를 연다(규격 7절 로그). 로그를 열 수 없어도 명령은 그대로 실행한다."""
    try:
        return get_logger(log_dir)
    except OSError:
        return None


def _close_logger(logger):
    """이번 실행에서 연 로그 파일을 닫는다. 열어 둔 채 두면 Windows 에서 로그 폴더를 지우거나 옮길 수 없다.
    get_logger 가 붙인 파일 핸들러(_moim_file_handler 표시)만 닫고 다른 핸들러는 건드리지 않는다."""
    if logger is None:
        return
    for handler in logger.handlers[:]:
        if getattr(handler, "_moim_file_handler", False):
            logger.removeHandler(handler)
            handler.close()


def _init_log_dir(config_path):
    """init 의 로그 폴더. 설정 파일을 만들기 전이므로 그 경로의 설정(없으면 기본값 logs)을 설정 파일 폴더 기준으로 쓴다.
    설정 파일을 만들 폴더가 없으면 None(로그 폴더를 만들면서 없는 폴더까지 생기지 않게)."""
    if not os.path.isdir(os.path.dirname(os.path.abspath(config_path))):
        return None
    try:
        return cfgmod.load(config_path).get("log_dir")
    except (ValueError, OSError):   # 이미 있는 설정 파일이 깨졌으면 기본값으로
        base = os.path.dirname(os.path.abspath(config_path))
        return os.path.join(base, cfgmod.DEFAULT["log_dir"])


def main(argv=None, out=print):
    args = build_parser().parse_args(argv)
    name = _command_name(args)
    logger = None
    try:
        if args.group == "init":
            logger = _open_logger(_init_log_dir(args.config))
            # 설정 파일만 만든다. 자료 파일은 처음 저장할 때 Store.save() 가 만든다.
            try:
                cfgmod.save_default(args.config)
            except FileNotFoundError:
                folder = str(pathlib.Path(args.config).parent)
                raise FileNotFoundError(f"설정 파일을 만들 폴더가 없습니다: {folder}") from None
            out(f"설정 파일을 만들었습니다: {args.config}")
        else:
            cfg = cfgmod.load(args.config)
            # 규격 7절 로그: 설정의 log_dir(설정 파일 폴더 기준)에 "명령 완료" 또는 "명령 오류: 이유"를 남긴다.
            logger = _open_logger(cfg.get("log_dir"))
            store = Store(cfg["data"]).load()
            if run(args, cfg, store, out):
                store.save()
        if logger is not None:
            logger.info(f"{name} 완료")
    except (ValueError, FileNotFoundError, FileExistsError) as exc:
        reason = " ".join(str(exc).splitlines())
        out(f"오류: {reason}")
        if logger is not None:
            logger.error(f"{name} 오류: {reason}")
        return 1
    except Exception as exc:
        # 예상하지 못한 오류(코드 결함)는 삼키지 않고 그대로 올리되(규격 7절 통합 실행), 로그에는 남긴다.
        if logger is not None:
            reason = " ".join(str(exc).splitlines())
            logger.error(f"{name} 오류(예상하지 못한 오류): {type(exc).__name__}: {reason}")
        raise
    finally:
        _close_logger(logger)
    return 0
