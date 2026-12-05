"""Scan tracked files AND the full git history for API keys / passwords (rubric C3 "no secrets in repository or its history").

  python scripts/scan_secrets.py            # exit 1 if anything is found; matches are masked in the output
Patterns cover the providers used here (Groq gsk_, OpenRouter sk-or-v1-, Anthropic, OpenAI, Google, AWS, GitHub),
private-key blocks and database URLs that contain a real-looking password. Documented placeholders are allowed.
"""
import re
import subprocess
import sys

PATTERNS = {
    "groq_key": re.compile(r"gsk_[A-Za-z0-9]{20,}"),
    "openrouter_key": re.compile(r"sk-or-v1-[A-Za-z0-9]{20,}"),
    "anthropic_key": re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"),
    "openai_style_key": re.compile(r"\bsk-(?!or-v1)[A-Za-z0-9]{32,}"),
    "google_key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "github_token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}"),
    "private_key_block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "db_url_with_password": re.compile(r"postgres(?:ql)?(?:\+\w+)?://[^:/\s@]+:([^@\s]{4,})@[^\s/]+"),
}
ALLOWED_DB_PASSWORDS = re.compile(r"CHANGE_ME|<|>|\[|\]|\$\{|YOUR|PASSWORD|rolelens_dev_password|REPLACE|\*\*\*|xxxx|example", re.I)
SKIP_SUFFIX = (".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".lock", ".woff", ".woff2", ".svg")


def mask(s: str) -> str:
    return s[:6] + "..." + s[-3:] if len(s) > 12 else "***"


def hits(line: str):
    for name, rx in PATTERNS.items():
        for m in rx.finditer(line):
            if name == "db_url_with_password" and ALLOWED_DB_PASSWORDS.search(m.group(1)):
                continue
            yield name, m.group(0)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def main() -> int:
    found = []
    for path in git("ls-files").splitlines():
        if path.lower().endswith(SKIP_SUFFIX) or path.endswith("package-lock.json"):
            continue
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for name, val in hits(line):
                found.append(("working tree", path, n, name, mask(val)))
    commit = ""
    for line in git("log", "--all", "-p", "--no-color", "--pretty=format:@@%h").splitlines():
        if line.startswith("@@"):
            commit = line[2:]
        elif line.startswith("+") and not line.startswith("+++"):
            for name, val in hits(line[1:]):
                found.append((f"history {commit}", "", 0, name, mask(val)))
    for where, path, n, name, val in found:
        print(f"FOUND {name:<22} {where} {path}:{n} {val}")
    print(f"scanned tracked files and {len(git('rev-list', '--all').split())} commits: {len(found)} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
