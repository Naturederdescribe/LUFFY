#!/usr/bin/env python3
import difflib
import os
import re
import subprocess
from pathlib import Path

README = Path("README.md")
MAIN_REF = os.environ.get("MAIN_REF", "origin/main")
HEAD_REF = os.environ.get("HEAD_REF", "HEAD")
HEADING = "### 📝 Complete TODO List"
ENTRY_RE = re.compile(r"^- \[ \] \*\*(.+?):(\d+)\*\* - (.*?)\s*$")


def git_show(ref, path):
    result = subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True, text=True)
    if result.returncode != 0:
        return None
    return result.stdout


def parse_todos(text):
    if text is None:
        return []
    todos = []
    for line_no, line in enumerate(text.splitlines(), 1):
        match = re.search(r"TODO\s*[:：]?\s*(.*)$", line)
        if not match:
            continue
        message = match.group(1).strip()
        todos.append({"line": line_no, "message": message})
    return todos


def main():
    changed = subprocess.check_output(
        ["git", "diff", "--name-only", MAIN_REF, HEAD_REF, "--", "*.py"],
        text=True,
    ).splitlines()
    changed = [p for p in changed if p]

    readme_text = README.read_text(encoding="utf-8")
    lines = readme_text.splitlines(keepends=True)
    heading_idx = next(i for i, line in enumerate(lines) if line.strip() == HEADING)
    next_section = next(
        i for i in range(heading_idx + 1, len(lines)) if lines[i].startswith("## ")
    )

    entries = []
    for line in lines[heading_idx + 1:next_section]:
        match = ENTRY_RE.match(line.rstrip("\n"))
        if match:
            entries.append({
                "path": match.group(1),
                "line": int(match.group(2)),
                "message": match.group(3),
            })
    original_count = len(entries)

    for path in changed:
        main_text = git_show(MAIN_REF, path)
        dev_text = git_show(HEAD_REF, path)
        if main_text is None or dev_text is None:
            continue

        main_lines = main_text.splitlines()
        dev_lines = dev_text.splitlines()
        main_todos = parse_todos(main_text)
        dev_todos = parse_todos(dev_text)
        dev_by_line = {todo["line"]: todo for todo in dev_todos}
        main_messages = {todo["message"] for todo in main_todos}

        matcher = difflib.SequenceMatcher(None, main_lines, dev_lines, autojunk=False)
        old_to_new = {}
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for offset in range(i2 - i1):
                    old_to_new[i1 + offset + 1] = j1 + offset + 1

        consumed_dev_lines = set()
        kept = []
        for entry in entries:
            if entry["path"] != path:
                kept.append(entry)
                continue

            new_line = old_to_new.get(entry["line"])
            if new_line is not None and new_line in dev_by_line:
                entry["line"] = new_line
                consumed_dev_lines.add(new_line)
                kept.append(entry)
                continue

            same_message = [
                todo for todo in dev_todos
                if todo["message"] == entry["message"] and todo["line"] not in consumed_dev_lines
            ]
            if same_message:
                todo = same_message[0]
                entry["line"] = todo["line"]
                consumed_dev_lines.add(todo["line"])
                kept.append(entry)

        entries = kept

        for todo in dev_todos:
            if todo["line"] in consumed_dev_lines:
                continue
            if todo["message"] not in main_messages:
                entries.append({
                    "path": path,
                    "line": todo["line"],
                    "message": todo["message"],
                })
                consumed_dev_lines.add(todo["line"])

    entries.sort(key=lambda item: (item["path"], item["line"]))

    entry_lines = [
        f"- [ ] **{entry['path']}:{entry['line']}** - {entry['message']}\n"
        for entry in entries
    ]
    new_lines = (
        lines[:heading_idx + 1]
        + ["\n"]
        + entry_lines
        + ["\n"]
        + lines[next_section:]
    )
    README.write_text("".join(new_lines), encoding="utf-8")

    print(f"Changed Python files: {changed}")
    print(f"TODO entries: {original_count} -> {len(entries)}")
    for entry in entries:
        if entry["path"] in changed:
            print(f"  {entry['path']}:{entry['line']} - {entry['message']}")


if __name__ == "__main__":
    main()
