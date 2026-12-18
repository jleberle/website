"""Run with python3 scripts/test_blog.py using the configured Hugo toolchain."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import blog


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=blog.ROOT, prefix=".blog-test-")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        settings = patch.multiple(blog, CONTENT=root / "content", NOTES=root / "Blog/Drafts")
        settings.start()
        self.addCleanup(settings.stop)
        shutil.copytree(blog.ROOT / "content", blog.CONTENT)
        self.note = blog.NOTES / "articles/2020-01-01-test-import.md"
        self.note.parent.mkdir(parents=True)
        self.note.write_text("---\ntitle: Test import\ntags: [Sports]\n---\n\nFirst.\n")
        self.post = blog.target(self.note)

    def publish(self, *flags):
        with patch.object(sys, "argv", ["blog", "publish", str(self.note), *flags]):
            blog.main()

    def test_images_and_edit(self):
        src = self.note.parent / "Test image.png"
        blog.run("magick", "-size", "600x400", "xc:green", src)
        self.note.write_text(self.note.read_text().replace("title:", "cover: Test image.png\ntitle:") +
                             "\n![One](Test%20image.png)\n\n![Two](Test%20image.png)\n\n`![Code](missing.png)`\n")
        self.publish()
        self.assertTrue(src.exists())
        self.assertFalse(self.note.exists())
        self.assertTrue((blog.NOTES.parent / "Published/articles" / self.note.name).exists())
        self.assertEqual(self.post.read_text().count("](cover.avif)"), 2)
        self.assertFalse((self.post.parent / "cover.jpg").exists())
        blog.edit(self.post)
        self.note.write_text(self.note.read_text().replace("First.", "Second."))
        self.publish()
        self.assertIn("Second.", self.post.read_text())
        blog.edit(self.post)
        self.post.write_text(self.post.read_text() + "Concurrent change")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.publish()
        self.assertTrue(self.note.exists())

    def test_failure(self):
        original = self.note.read_text()
        self.note.write_text(original + "![Missing](missing.jpg)")
        with self.assertRaisesRegex(ValueError, "Missing attachment"):
            self.publish()
        self.assertFalse(self.post.exists())
        self.note.write_text(original)
        self.decline_publish()
        self.assertFalse(self.post.parent.exists())
        self.assertEqual(self.note.read_text(), original)

    def decline_publish(self):
        real = blog.run

        def decline(*args, **kwargs):
            if args[0] == "scripts/ship.sh":
                raise subprocess.CalledProcessError(1, args)
            return real(*args, **kwargs)

        with patch.object(blog, "run", decline), self.assertRaises(subprocess.CalledProcessError):
            self.publish("--push")

    def test_new_draft(self):
        args = ["article", "--batch", "--title", "Montréal’s weather", "--tags", "Sports, Media"]
        env = dict(os.environ, WEBSITE_DRAFTS_DIR=str(blog.NOTES))
        def create(*flags):
            return subprocess.check_output(["scripts/newpost.sh", *args, *flags], text=True, env=env).strip()
        path = blog.NOTES / create("--print-target")
        self.assertEqual(create("--print-slug"), "montreals-weather")
        self.assertFalse(path.exists())
        create("--no-edit")
        meta, _ = blog.read_note(path.read_text())
        self.assertEqual(meta["tags"], ["Sports", "Media"])
        self.assertTrue(meta["draft"])
        self.assertTrue(create("--print-target").endswith("-2.md"))
        self.assertEqual(blog.read_note(create("--print"))[0]["slug"], "montreals-weather-2")

    def test_replace_cover(self):
        for color in ("red", "blue"):
            blog.run("magick", "-size", "600x400", "xc:" + color, self.note.parent / (color + ".png"))
        self.note.write_text(self.note.read_text().replace("title:", "cover: red.png\ntitle:"))
        self.publish()
        blog.edit(self.post)
        self.note.write_text(self.note.read_text().replace("cover.avif", "blue.png"))
        files = [self.post, *(self.post.parent / name for name in blog.COVERS)]
        before = [file.read_bytes() for file in files]
        self.decline_publish()
        self.assertEqual(before, [file.read_bytes() for file in files])
        self.assertTrue(self.note.exists())
        self.publish()
        for old, file in zip(before[1:], files[1:]):
            self.assertNotEqual(old, file.read_bytes())
        blog.edit(self.post)
        blog.run("scripts/add-images.sh", self.post.parent, "--replace-cover", self.note.parent / "red.png")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.publish()

    def test_converter(self):
        image = self.note.parent / "original.jpg"
        blog.run("magick", "-size", "600x400", "xc:yellow", image)
        self.post.parent.mkdir()
        self.post.touch()
        blog.run("scripts/add-images.sh", self.post.parent, "--cover", image)
        self.assertTrue(image.is_file())
        before = [(self.post.parent / name).read_bytes() for name in blog.COVERS]
        broken = self.note.parent / "bad.png"
        broken.write_bytes(b"not an image")
        with self.assertRaises(subprocess.CalledProcessError):
            blog.run("scripts/add-images.sh", self.post.parent, "--replace-cover", broken)
        self.assertEqual(before, [(self.post.parent / name).read_bytes() for name in blog.COVERS])

    def test_body_images(self):
        src = self.note.parent / "A photo.png"
        blog.run("magick", "-size", "600x400", "xc:green", src)
        second = self.note.parent / "a-photo.png"
        shutil.copyfile(src, second)
        self.note.write_text(self.note.read_text() +
                             "\n![One](A%20photo.png)\n\n![Two](A%20photo.png)\n\n![Three](a-photo.png)\n")
        self.publish()
        self.assertEqual(self.post.read_text().count("](a-photo.avif)"), 2)
        self.assertTrue((self.post.parent / "a-photo-2.avif").exists())
        self.assertTrue(src.exists() and second.exists())

    def test_broken_build(self):
        self.note.write_text(self.note.read_text() + "{{< missing-shortcode >}}")
        with self.assertRaises(subprocess.CalledProcessError):
            self.publish()
        self.assertTrue(self.note.exists())
        self.assertFalse(self.post.exists())

    def test_quote(self):
        quoted = blog.NOTES / "quotes" / self.note.name
        quoted.parent.mkdir()
        self.note = self.note.rename(quoted)
        self.publish()
        self.assertTrue(blog.target(quoted).is_file())


if __name__ == "__main__":
    os.chdir(blog.ROOT)
    unittest.main()
