"""Command line: python -m hstk init|audit|waive|check."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from hstk.humancheck import CHECK_FILE, load_checks, record_check
from hstk.profile import (PROFILE_DIR, PROFILE_FILE, DossierProfile, draft_profile,
                          load_profile, profile_problems, save_profile, undeclared_word_files)
from hstk.report import counts, status_lines, validate_run_id, write_run
from hstk.waivers import WAIVER_FILE, add_waiver, apply_waivers, load_waivers


class CliError(Exception):
    """A user-facing problem: printed as one Vietnamese line, exit code 2."""


class ProfileError(CliError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def _oneline(exc: Exception, limit: int = 300) -> str:
    return " ".join(str(exc).split())[:limit]


def _read_profile(root: Path) -> DossierProfile:
    path = root / PROFILE_DIR / PROFILE_FILE
    try:
        return load_profile(root)
    except FileNotFoundError:
        raise CliError(f"Không thấy bản khai khuôn {path}. Chạy `python -m hstk init <thư mục hồ sơ>` "
                       "để tạo bản nháp.") from None
    except (ValueError, OSError) as exc:  # ValueError covers JSON and pydantic validation errors
        raise CliError(f"Bản khai khuôn {path} không đọc được hoặc không hợp lệ: {_oneline(exc)}") from None


def _read_waivers(root: Path):
    try:
        return load_waivers(root)
    except (ValueError, OSError) as exc:
        raise CliError(f"Tệp quyết định {root / WAIVER_FILE} không đọc được hoặc không hợp lệ "
                       f"(giu_nguyen.json): {_oneline(exc)}") from None


def _read_checks(root: Path):
    try:
        return load_checks(root)
    except (ValueError, OSError) as exc:
        raise CliError(f"Tệp kết quả kiểm có người {root / CHECK_FILE} (kiem_nguoi.json) không đọc được "
                       f"hoặc không hợp lệ: {_oneline(exc)}") from None


def _read_packs(profile: DossierProfile):
    from hstk.rulepack import default_pack_dir, load_packs

    pack_dir = default_pack_dir()
    packs = []
    for name in profile.active_packs:
        try:
            packs += load_packs(pack_dir, [name])
        except FileNotFoundError:
            raise CliError(f"Không tìm thấy gói luật {name} trong {pack_dir}.") from None
        except (ValueError, OSError) as exc:
            raise CliError(f"Gói luật {name} trong {pack_dir} không đọc được hoặc không hợp lệ: "
                           f"{_oneline(exc)}") from None
    return packs


def _pack_origins(profile: DossierProfile) -> dict[str, str]:
    """pack_id -> «sha256 <12 hex>, gói của plugin | GÓI NGOÀI PLUGIN (HSTK_PACK_DIR)» for the packs just loaded."""
    import json

    from hstk.rulepack import default_pack_dir, pack_origin

    pack_dir, out = default_pack_dir(), {}
    for name in profile.active_packs:
        try:
            out[json.loads((pack_dir / name).read_text(encoding="utf-8"))["pack_id"]] = pack_origin(pack_dir, name)
        except (OSError, ValueError, KeyError):
            continue
    return out


def _read_tied_profile(root: Path) -> DossierProfile:
    """The profile of root, refused when its stored root points at another folder."""
    profile = _read_profile(root)
    stored = Path(profile.root).resolve()
    if os.path.normcase(str(stored)) != os.path.normcase(str(root)):
        raise CliError(f"Thư mục hồ sơ đang chạy ({root}) khác giá trị root trong ho_so.json ({stored}). "
                       "Sửa root trong ho_so.json hoặc chạy `python -m hstk init --force <thư mục>`.")
    return profile


def _complete_profile(root: Path) -> DossierProfile:
    """The tied profile, refused (ProfileError, exit 2) while it has open problems, as `audit` does."""
    profile = _read_tied_profile(root)
    problems = profile_problems(profile)
    if problems:
        raise ProfileError(problems)
    return profile


def run(root: Path, run_id: str):
    """Full audit pipeline; writes only under <root>/_hstk/. Raises CliError for user-facing problems."""
    try:
        validate_run_id(run_id)
    except ValueError as exc:
        raise CliError(str(exc)) from None
    root = Path(root).resolve()
    profile = _read_tied_profile(root)
    problems = profile_problems(profile)
    if problems:
        raise ProfileError(problems)
    import hstk.rules  # noqa: F401 - registers the rules
    from hstk.engine import run_audit
    from hstk.extract import extract_all

    packs = _read_packs(profile)
    waivers = _read_waivers(root)
    checks = _read_checks(root)
    facts = extract_all(profile)
    result = run_audit(profile, facts, packs)
    result.findings = apply_waivers(result.findings, waivers)
    paths = write_run(profile, facts, result, run_id, packs, waivers, checks, _pack_origins(profile))
    return profile, result, packs, paths, checks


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
        profile: DossierProfile = _read_profile(root)
    else:
        profile = draft_profile(root)
        save_profile(profile)
        print(f"Đã ghi bản khai nháp: {path}")
    problems = profile_problems(profile)
    print("Các trường còn trống hoặc chưa xác nhận:" if problems else "Bản khai đã đủ.")
    for line in problems:
        print(f"- {line}")
    word = undeclared_word_files(profile)
    if word:
        print("Tệp Word chưa khai trong bản khai (không được kiểm); khai chúng trong `documents` nếu cần kiểm:")
        for rel in word:
            print(f"- {rel}")
    return 0


def _cmd_audit(args) -> int:
    root = _root(args.root)
    if root is None:
        return 2
    run_id = args.run_id if args.run_id is not None else datetime.now().strftime("%Y%m%d-%H%M")
    try:
        profile, result, packs, paths, checks = run(root, run_id)
    except ProfileError as exc:
        print("Bản khai khuôn chưa đạt, không chạy rà soát:")
        for line in exc.problems:
            print(f"- {line}")
        return 2
    for line in status_lines(counts(result, packs, profile.mark, checks), result.clauses_run):
        print(line)
    print(f"Báo cáo: {paths['report']}")
    return 0


def _latest_finding_ids(root: Path) -> tuple[str | None, set[str]]:
    """(name, finding ids) of the most recently written phat_hien/*.jsonl; (None, set()) if there is none."""
    runs = sorted((p for p in (root / PROFILE_DIR / "phat_hien").glob("*.jsonl") if p.is_file()),
                  key=lambda p: (p.stat().st_mtime, p.name))
    if not runs:
        return None, set()
    ids: set[str] = set()
    for line in runs[-1].read_text(encoding="utf-8").splitlines():
        try:
            ids.add(json.loads(line)["finding_id"])
        except (ValueError, KeyError, TypeError):
            continue
    return runs[-1].name, ids


def _cmd_waive(args) -> int:
    root = _root(args.root)
    if root is None:
        return 2
    if not args.finding_id.strip() or not args.reason.strip():
        raise CliError("Cần có mã phát hiện và lý do (--reason) không để trống.")
    _complete_profile(root)
    fid = args.finding_id.strip()
    try:
        latest, known = _latest_finding_ids(root)
    except OSError:
        latest, known = None, set()
    if latest is None:
        print(f"Cảnh báo: chưa có kết quả rà soát nào trong {PROFILE_DIR}/phat_hien nên không đối chiếu được mã {fid}.")
    elif fid not in known:
        print(f"Cảnh báo: mã {fid} không có trong lần rà soát gần nhất ({latest}); "
              "quyết định vẫn được ghi nhưng có thể không khớp phát hiện nào.")
    try:
        w = add_waiver(root, args.finding_id.strip(), args.reason.strip())
    except (ValueError, OSError) as exc:
        raise CliError(f"Không ghi được tệp quyết định {root / WAIVER_FILE} (giu_nguyen.json): "
                       f"{_oneline(exc)}") from None
    print(f"Đã ghi quyết định giữ nguyên cho {w.finding_id} ({w.decided_by}, {w.decided_on}).")
    return 0


_RESULTS = {"dat": "DAT", "khong-dat": "KHONG_DAT"}


def _cmd_check(args) -> int:
    root = _root(args.root)
    if root is None:
        return 2
    profile = _complete_profile(root)
    packs = _read_packs(profile)
    try:
        c = record_check(root, args.clause_id, _RESULTS[args.result], args.by, args.note, packs)
    except ValueError as exc:
        raise CliError(_oneline(exc)) from None
    except OSError as exc:
        raise CliError(f"Không ghi được tệp {root / CHECK_FILE} (kiem_nguoi.json): {_oneline(exc)}") from None
    print(f"Đã ghi kết quả kiểm có người cho {c.clause_id}: {c.result} ({c.checked_by}, {c.checked_on}).")
    return 0


def _cmd_luat(args) -> int:
    from hstk import luat

    try:
        if args.luat_command == "list":
            return luat.cmd_list(args.pack)
        if args.luat_command == "diff":
            return luat.cmd_diff(args.pack)
        if args.luat_command == "verify-request":
            return luat.cmd_verify_request(args.pack, args.pdf, args.out)
        if args.luat_command == "verify-import":
            return luat.cmd_verify_import(args.pack, args.result, args.by)
        return luat.cmd_approve(args.pack, args.all, args.clause, args.by, args.note, args.reject)
    except luat.LuatError as exc:
        raise CliError(str(exc)) from None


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
    p = sub.add_parser("check", help="ghi kết quả một mục kiểm có người")
    p.add_argument("root")
    p.add_argument("clause_id")
    p.add_argument("--result", required=True, choices=sorted(_RESULTS))
    p.add_argument("--by", required=True)
    p.add_argument("--note", required=True)
    p.set_defaults(func=_cmd_check)
    p = sub.add_parser("luat", help="quản trị luật: liệt kê, so khác, đối chiếu nguồn, ghi quyết định duyệt")
    lsub = p.add_subparsers(dest="luat_command", required=True)
    q = lsub.add_parser("list", help="liệt kê điều khoản, trạng thái duyệt và nguồn")
    q.add_argument("pack", nargs="?")
    q = lsub.add_parser("diff", help="so với ấn bản đã duyệt gần nhất")
    q.add_argument("pack")
    q = lsub.add_parser("verify-request", help="lập yêu cầu đối chiếu nguồn: ảnh trang và tệp yêu cầu")
    q.add_argument("pack")
    q.add_argument("--pdf", required=True)
    q.add_argument("--out", required=True)
    q = lsub.add_parser("verify-import", help="nhập kết quả đối chiếu nguồn")
    q.add_argument("pack")
    q.add_argument("result")
    q.add_argument("--by")
    q = lsub.add_parser("approve", help="ghi quyết định duyệt của CEO")
    q.add_argument("pack")
    q.add_argument("--all", action="store_true")
    q.add_argument("--clause", nargs="+", action="extend")
    q.add_argument("--by")
    q.add_argument("--note")
    q.add_argument("--reject", action="store_true")
    p.set_defaults(func=_cmd_luat)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ProfileError as exc:
        print("Bản khai khuôn chưa đạt, không thực hiện lệnh:")
        for line in exc.problems:
            print(f"- {line}")
        return 2
    except CliError as exc:
        print(exc)
        return 2
    except Exception as exc:  # last resort: one Vietnamese line; HSTK_DEBUG=1 shows the traceback
        if os.environ.get("HSTK_DEBUG") == "1":
            raise
        print(f"Lỗi không lường trước: {type(exc).__name__}: {_oneline(exc)}")
        return 2
