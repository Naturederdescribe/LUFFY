import re
import subprocess
from pathlib import Path

HEADING = "### 📝 Complete TODO List"
ENTRY_RE = re.compile(r"^- \[ \] \*\*(.+?):(\d+)\*\* - (.*?)\s*$")
CHANGED = {"luffy/deepscaler/utils.py", "luffy/verl/verl/protocol.py"}


def split_readme(text):
    lines = text.splitlines(keepends=True)
    h = next(i for i, line in enumerate(lines) if line.strip() == HEADING)
    n = next(i for i in range(h + 1, len(lines)) if lines[i].startswith("## "))
    return lines[:h + 1], lines[h + 1:n], lines[n:]


def entries(section):
    out = []
    for line in section:
        m = ENTRY_RE.match(line.rstrip("\n"))
        if m:
            out.append((m.group(1), int(m.group(2)), m.group(3)))
    return out


def source_todos(path):
    text = subprocess.check_output(["git", "show", f"HEAD:{path}"], text=True)
    result = []
    for line_no, line in enumerate(text.splitlines(), 1):
        m = re.search(r"TODO\s*[:：]?\s*(.*)$", line)
        if m:
            result.append((path, line_no, m.group(1).strip()))
    return result


main_text = subprocess.check_output(["git", "show", "origin/main:README.md"], text=True)
dev_text = Path("README.md").read_text()
main_pre, main_section, main_suf = split_readme(main_text)
dev_pre, dev_section, dev_suf = split_readme(dev_text)
assert main_pre == dev_pre, "Prefix outside TODO section changed"
assert main_suf == dev_suf, "Suffix outside TODO section changed"
assert dev_text.count(HEADING) == 1, "Heading missing or duplicated"

main_entries = entries(main_section)
dev_entries = entries(dev_section)
assert len(dev_entries) == 215, len(dev_entries)
assert dev_entries == sorted(dev_entries, key=lambda x: (x[0], x[1])), "Entries not sorted"

main_unchanged = [e for e in main_entries if e[0] not in CHANGED]
dev_unchanged = [e for e in dev_entries if e[0] not in CHANGED]
assert main_unchanged == dev_unchanged, "Unchanged-file entries were altered"

for path in CHANGED:
    expected_source = source_todos(path)
    expected_readme = [e for e in dev_entries if e[0] == path]
    assert expected_source == expected_readme, (
        f"{path}: source TODOs and README entries differ\n"
        f"source={expected_source}\nreadme={expected_readme}"
    )

removed = [
    "Implement OpenAI API client initialization",
    "Add proper authentication handling",
    "Implement exponential backoff retry logic for rate limits",
    "Add comprehensive error handling for different API errors",
    "Implement response parsing and validation",
    "Implement batch dimension folding for efficient processing",
    "Add validation for batch size compatibility",
    "Handle edge cases where batch_size is not divisible by new_batch_size",
    "Implement batch dimension unfolding functionality",
    "Add support for variable batch dimensions",
    "Handle non-tensor batch data reshaping properly",
]
dev_messages = {e[2] for e in dev_entries}
for message in removed:
    assert message not in dev_messages, f"Completed TODO still listed: {message}"

print("VALIDATION PASSED")
print(f"README entries: {len(dev_entries)}")
print(f"Unchanged-file entries preserved: {len(dev_unchanged)}")
for path in sorted(CHANGED):
    print(f"{path}: {sum(1 for e in dev_entries if e[0] == path)} entries")
    for e in dev_entries:
        if e[0] == path:
            print(f"  {e[1]} - {e[2]}")
