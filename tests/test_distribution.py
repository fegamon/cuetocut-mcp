import unittest

from public_check import check_file


class Distribution(unittest.TestCase):
    def test_reject_private_artifacts(self):
        for name, data in [
            ("studio/job.json", b"{}"), (".runtime/tool.exe", b"x"),
            ("misc/one.py", b"no"), (".env", b"no"), ("tests/sample.mp4", b"no"),
            ("docs/demo.md", b"person" + b"@" + b"example.org"),
            ("demo.py", b"token = 'ghp_" + b"a"*36 + b"'"),
            ("notes.md", b"C:/" + b"Users/" + b"sample/file"),
            ("docs/intro.md", b"/ho" + b"me/user/data"),
            ("tests/network.py", b"https:" + b"//host.invalid/asset"),
        ]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                check_file(name, data)

    def test_public_text(self):
        check_file("docs/intro.md", b"[GitHub](https://docs.github.com/)")
        check_file("tests/test_one.py", b"print('test')")
        check_file("LICENSE", b"MIT License")
