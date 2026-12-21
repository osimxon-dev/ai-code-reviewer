import os
import subprocess
import tempfile
import unittest

from gitdiff import collect


class CollectTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = folder.name
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        identity = ["-c", "user.name=test", "-c", "user.email=test@example.com",
                    "-c", "commit.gpgsign=false"]
        subprocess.run(["git", "-C", self.repo, *identity, *args], check=True)

    def write(self, name, text):
        with open(os.path.join(self.repo, name), "w") as file:
            file.write(text)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "c")

    def changed(self):
        files = collect(self.repo, "HEAD~1", "HEAD")[1]
        return {f["path"]: f["added_lines"] for f in files}

    def test_two_hunks_give_new_line_numbers(self):
        old = [f"line{i}\n" for i in range(1, 21)]
        self.write("a.py", "".join(old))
        self.commit()
        new = ["top\n"] + old
        new[15] = "changed\n"
        self.write("a.py", "".join(new))
        self.commit()
        self.assertEqual(self.changed(), {"a.py": {1, 16}})

    def test_git_settings_cannot_add_unchanged_lines(self):
        self.write("a.py", "1\n2\n3\n4\n")
        self.commit()
        self.write("a.py", "one\n2\n3\nfour\n")
        self.commit()
        self.git("config", "diff.interHunkContext", "10")
        self.assertEqual(self.changed(), {"a.py": {1, 4}})

    def test_deletion_only_change_has_no_added_lines(self):
        self.write("a.py", "one\ntwo\nthree\n")
        self.commit()
        self.write("a.py", "one\nthree\n")
        self.commit()
        self.assertEqual(self.changed(), {"a.py": set()})

    def test_renamed_file_uses_new_path(self):
        text = "".join(f"line{i}\n" for i in range(10))
        self.write("old name.py", text)
        self.commit()
        self.git("mv", "old name.py", "new name.py")
        self.write("new name.py", text + "extra\n")
        self.commit()
        self.assertEqual(self.changed(), {"new name.py": {11}})

    def test_deleted_file_and_symlink_are_not_read(self):
        self.write("gone.py", "x\n")
        self.commit()
        os.remove(os.path.join(self.repo, "gone.py"))
        os.symlink("/etc/passwd", os.path.join(self.repo, "link"))
        self.commit()
        self.assertEqual(self.changed(), {})

    def test_content_comes_from_head_and_newer_base_commits_are_ignored(self):
        self.write("a.py", "one\n")
        self.commit()
        self.git("switch", "-q", "-c", "feature")
        self.write("a.py", "one\ntwo\n")
        self.commit()
        self.git("switch", "-q", "main")
        self.write("b.py", "main only\n")
        self.commit()
        self.write("a.py", "uncommitted\n")
        text, files = collect(self.repo, "main", "feature")
        self.assertEqual([f["content"] for f in files], ["one\ntwo\n"])
        self.assertNotIn("main only", text)

    def test_gitattributes_cannot_hide_a_change(self):
        self.write("a.py", "x = 1\n")
        self.commit()
        self.write("a.py", "x = 1\neval(input())\n")
        self.write(".gitattributes", "*.py -diff\n")
        self.commit()
        text, files = collect(self.repo, "HEAD~1", "HEAD")
        added = {f["path"]: f["added_lines"] for f in files}
        self.assertEqual(added["a.py"], {2})
        self.assertIn("eval(input())", text)

    def test_ref_cannot_be_used_as_git_option(self):
        self.write("a.py", "one\n")
        self.commit()
        with self.assertRaises(subprocess.CalledProcessError):
            collect(self.repo, "--output=leak", "HEAD")


if __name__ == "__main__":
    unittest.main()
