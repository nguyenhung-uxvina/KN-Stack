"""Command line: python -m hstk init|audit|waive."""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from hstk.profile import (PROFILE_DIR, PROFILE_FILE, DossierProfile, draft_profile,
                          load_profile, profile_problems, save_profile)
from hstk.report import counts, summary_lines, write_run
from hstk.waivers import add_waiver, apply_waivers, load_waivers

_BAD_ID_CHARS = '/\\:*?"<>|'


class ProfileError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def run(root: Path, run_id: str):
    """Full audit pipeline; writes only under <root>/_hstk/. Raises ProfileError on profile problems."""
    profile = load_profile(root)
    problems = profile_problems(profile)
    if problems:
        raise ProfileError(problems)
    import hstk.rules  # noqa: F401 - registers the rules
    from hstk.engine import run_audit
    from hstk.extract import extract_all
    from hstk.rulepack import default_pack_dir, load_packs

    packs = load_packs(default_pack_dir(), profile.active_packs)
    facts = extract_all(profile)
    result = run_audit(profile, facts, packs)
    waivers = load_waivers(root)
    result.findings = apply_waivers(result.findings, waivers)
    paths = write_run(profile, facts, result, run_id, packs, waivers)
    return profile, result, packs, paths


def _root(arg: str) -> Path | None:
    p = Path(arg)
    if not p.is_dir():
        print(f"Không tìm thấy thư mục hồ sơ: {arg}")
        return None
    return p.resolve()


def _cmd_init(args) -> int:
    root = _root(args.root)
    if root is None:
        return 2
    path = root / PROFILE_DIR / PROFILE_FILE
    if path.exists() and not args.force:
        print(f"Bản khai khuôn đã có: {path} (dùng --force để ghi đè).")
        profile: DossierProfile = load_profile(root)
    else:
        profile = draft_profile(root)
        save_profile(profile)
        print(f"Đã ghi bản khai nháp: {path}")
    problems = profile_problems(profile)
    print("Các trường còn trống hoặc chưa xác nhận:" if problems else "Bản khai đã đủ.")
    for line in problems:
        print(f"- {line}")
    return 0


def _cmd_audit(args) -> int:
    root = _root(args.root)
    if root is None:
        return 2
    run_id = args.run_id or datetime.now().strftime("%Y%m%d-%H%M")
    if any(ch in run_id for ch in _BAD_ID_CHARS):
        print(f"Mã lần chạy không hợp lệ: {run_id!r}")
        return 2
    try:
        profile, result, packs, paths = run(root, run_id)
    except FileNotFoundError as exc:
        print(f"Không chạy được: {exc}")
        return 2
    except ProfileError as exc:
        print("Bản khai khuôn chưa đạt, không chạy rà soát:")
        for line in exc.problems:
            print(f"- {line}")
        return 2
    for line in summary_lines(counts(result, packs, profile.mark)):
        print(line)
    print(f"Báo cáo: {paths['report']}")
    return 0


def _cmd_waive(args) -> int:
    root = _root(args.root)
    if root is None:
        return 2
    w = add_waiver(root, args.finding_id, args.reason)
    print(f"Đã ghi quyết định giữ nguyên cho {w.finding_id} ({w.decided_by}, {w.decided_on}).")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(prog="hstk", description="Rà soát hồ sơ thiết kế bằng luật xác định.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init", help="ghi bản khai nháp")
    p.add_argument("root")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=_cmd_init)
    p = sub.add_parser("audit", help="chạy rà soát")
    p.add_argument("root")
    p.add_argument("--run-id")
    p.set_defaults(func=_cmd_audit)
    p = sub.add_parser("waive", help="ghi quyết định giữ nguyên")
    p.add_argument("root")
    p.add_argument("finding_id")
    p.add_argument("--reason", required=True)
    p.set_defaults(func=_cmd_waive)
    args = parser.parse_args(argv)
    return args.func(args)
