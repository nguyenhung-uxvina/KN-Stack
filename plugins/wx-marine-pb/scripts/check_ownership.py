#!/usr/bin/env python3
"""Consistency checks for the wx-marine-pb plugin (and optionally a project).

Plugin checks:
  1. Every agent file has valid frontmatter (name == filename, description,
     model, color, tools list).
  2. Every catalogue row has exactly one owner (or an `A\\|B` fallback pair),
     every owner is an existing agent, codes and TT are unique, and the
     condition keyword is known.
  3. Every agent named in agent-rules.md exists as a file.

Project check (--project <HS>): the generated Danh_muc_ho_so_dang_kiem.md has
one enabled owner per row according to Project_profile.md section 5.

Exit code 0 = no errors. Standard library only.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
AGENTS = PLUGIN / "agents"
REFS = PLUGIN / "skills" / "marine-pb-method" / "references"
COLORS = {"blue", "cyan", "green", "yellow", "magenta", "red"}
MODELS = {"inherit", "sonnet", "opus", "haiku"}
CONDITIONS = {"luon", "tu_hanh", "c2", "tb", "co_nguoi", "ban_ngam", "noi_dac_biet"}
ROW_RE = re.compile(r"^[A-I]\.\d+$")


def split_row(line: str) -> list[str]:
    cells = re.split(r"(?<!\\)\|", line.strip())
    return [c.strip() for c in cells[1:-1]]


def frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    out["_body_len"] = len(text) - m.end()
    return out


def check_agents(errors: list[str]) -> set[str]:
    names = set()
    for f in sorted(AGENTS.glob("*.md")):
        fm = frontmatter(f)
        if not fm:
            errors.append(f"{f.name}: missing frontmatter")
            continue
        name = fm.get("name", "")
        names.add(name)
        if name != f.stem:
            errors.append(f"{f.name}: name '{name}' != filename")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}[a-z0-9]", name):
            errors.append(f"{f.name}: invalid name")
        if len(fm.get("description", "")) < 50:
            errors.append(f"{f.name}: description too short")
        if fm.get("model") not in MODELS:
            errors.append(f"{f.name}: invalid model '{fm.get('model')}'")
        if fm.get("color") not in COLORS:
            errors.append(f"{f.name}: invalid color '{fm.get('color')}'")
        if not fm.get("tools", "").startswith("["):
            errors.append(f"{f.name}: tools must be a JSON-style list")
        if not 20 <= fm["_body_len"] <= 10000:
            errors.append(f"{f.name}: body length {fm['_body_len']} outside 20..10000")
    return names


def catalogue_rows(path: Path) -> list[list[str]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("|"):
            cells = split_row(line)
            if len(cells) == 8 and ROW_RE.match(cells[0]):
                rows.append(cells)
    return rows


def check_catalogue(errors: list[str], agents: set[str]) -> int:
    rows = catalogue_rows(REFS / "dossier-catalog.md")
    if not rows:
        errors.append("dossier-catalog.md: no rows parsed")
    seen_tt, seen_ma = set(), set()
    for tt, ma, _ten, _kt, _chot, owner, _gop, cond in rows:
        if tt in seen_tt:
            errors.append(f"catalogue: duplicate TT {tt}")
        if ma in seen_ma:
            errors.append(f"catalogue: duplicate code {ma}")
        seen_tt.add(tt)
        seen_ma.add(ma)
        owners = [o.strip() for o in owner.split("\\|")]
        if len(owners) > 2 or any(not o for o in owners):
            errors.append(f"catalogue {tt}: owner '{owner}' must be one agent or A\\|B")
        for o in owners:
            if o not in agents:
                errors.append(f"catalogue {tt}: owner '{o}' is not an agent file")
        for c in cond.split("+"):
            if c.strip() not in CONDITIONS:
                errors.append(f"catalogue {tt}: unknown condition '{cond}'")
    return len(rows)


def check_rules(errors: list[str], agents: set[str]) -> None:
    text = (REFS / "agent-rules.md").read_text(encoding="utf-8")
    for name in sorted(set(re.findall(r"`(mpb-[a-z0-9-]+)`", text))):
        if name not in agents:
            errors.append(f"agent-rules.md mentions missing agent {name}")


def check_project(errors: list[str], hs: Path) -> int:
    profile = (hs / "00_Phuong_phap" / "Project_profile.md").read_text(encoding="utf-8")
    disabled = set()
    for line in profile.splitlines():
        cells = split_row(line) if line.startswith("|") else []
        if len(cells) == 3 and cells[0].startswith("mpb-") and cells[1] == "khong":
            disabled.add(cells[0])
    rows = catalogue_rows(hs / "90_Dang_kiem" / "Danh_muc_ho_so_dang_kiem.md")
    for tt, _ma, _ten, _kt, _chot, owner, _gop, _st in rows:
        if "|" in owner:
            errors.append(f"project {tt}: unresolved owner '{owner}'")
        elif owner in disabled:
            errors.append(f"project {tt}: owner {owner} is disabled in profile")
    return len(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description="wx-marine-pb ownership checks")
    ap.add_argument("--project", help="Path to a project <HS> folder to check as well")
    args = ap.parse_args()
    errors: list[str] = []
    agents = check_agents(errors)
    n_rows = check_catalogue(errors, agents)
    check_rules(errors, agents)
    summary = f"agents={len(agents)} catalogue_rows={n_rows}"
    if args.project:
        summary += f" project_rows={check_project(errors, Path(args.project))}"
    for e in errors:
        print("ERROR:", e)
    print(f"{summary} errors={len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
