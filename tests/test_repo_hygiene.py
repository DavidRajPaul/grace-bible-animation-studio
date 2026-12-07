"""Private artwork, renders, voices and model weights must never be tracked in Git.

Rig manifests may hold coordinates and SHA-256 hashes only. Licensed fixtures can be added to
ALLOWED with a note on their licence."""
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FORBIDDEN_EXT = {".png", ".jpg", ".jpeg", ".webp", ".psd", ".kra", ".tif", ".tiff", ".gif",
                 ".mp4", ".mov", ".mkv", ".webm", ".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac",
                 ".onnx", ".bin", ".pth", ".pt", ".safetensors", ".ckpt", ".npz", ".npy", ".zip", ".7z"}
FORBIDDEN_DIRS = {"private", "pack", "x4", "previews", "renders", "evidence"}
ALLOWED: set[str] = set()   # e.g. {"tests/fixtures/cc0_texture.png"}  (licensed fixture assets only)


class RepoHygieneTests(unittest.TestCase):
    def tracked(self):
        try:
            out = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True)
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("not a git checkout")
        return [f for f in out.stdout.decode().split("\0") if f]

    def test_no_private_media_or_weights_are_tracked(self):
        bad = [f for f in self.tracked() if f not in ALLOWED and
               (Path(f).suffix.lower() in FORBIDDEN_EXT or set(Path(f).parts[:-1]) & FORBIDDEN_DIRS)]
        self.assertEqual(bad, [], "private art, media or weights must stay out of Git")


if __name__ == "__main__":
    unittest.main()
