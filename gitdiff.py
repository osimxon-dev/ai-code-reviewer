"""Collect what changed between two commits, reading only from Git objects."""
import os
import re
import subprocess
import sys

REGULAR_FILE = ("100644", "100755")  # anything else: deleted, symlink, submodule
HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", re.MULTILINE)


def git(repo, *args):
    command = ["git", "-C", repo, "--literal-pathspecs", *args]
    output = subprocess.run(command, capture_output=True, check=True).stdout
    return output.decode("utf-8", errors="replace")


def diff(repo, *args):
    # The repo is untrusted: never let its config run an external diff program.
    # Attributes come from an empty tree, so a pull request cannot hide its code
    # from the review with a .gitattributes line such as "*.py -diff".
    empty = git(repo, "hash-object", "-t", "tree", os.devnull).strip()
    return git(repo, "--attr-source=" + empty, "diff", "--no-ext-diff",
               "--no-textconv", "--no-color", "--find-renames", *args)


def resolve(repo, ref):
    # --end-of-options: a ref like "--output=x" must not be read as a flag.
    return git(repo, "rev-parse", "--verify", "--end-of-options",
               ref + "^{commit}").strip()


def added_lines(repo, base, head, paths):
    lines = set()
    # A diff.interHunkContext setting would merge hunks and count unchanged lines.
    output = diff(repo, "-U0", "--inter-hunk-context=0", base, head, "--", *paths)
    for start, count in HUNK.findall(output):
        lines.update(range(int(start), int(start) + int(count or 1)))
    return lines


def collect(repo, base, head):
    """Return (diff_text, files); each file has path, content and added_lines."""
    head = resolve(repo, head)
    # Compare from the common ancestor, so newer commits on base are ignored.
    base = git(repo, "merge-base", resolve(repo, base), head).strip()

    files = []
    fields = iter(diff(repo, "--raw", "-z", "--no-abbrev", base, head).split("\0"))
    for info in fields:
        if not info:
            continue
        _, mode, _, blob, status = info.split()
        paths = [next(fields)]
        if status[0] in "RC":  # rename or copy: old path, then new path
            paths.append(next(fields))
        if mode not in REGULAR_FILE:
            continue
        content = git(repo, "cat-file", "blob", blob)
        if "\0" in content:  # binary
            continue
        files.append({"path": paths[-1], "content": content,
                      "added_lines": added_lines(repo, base, head, paths)})
    return diff(repo, base, head), files


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python3 gitdiff.py BASE HEAD")
    for changed in collect(".", sys.argv[1], sys.argv[2])[1]:
        print(changed["path"], sorted(changed["added_lines"]))
