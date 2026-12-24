import subprocess
import pytest
from khatem import paths


def ignored(path):
    """Whether git would leave this path out."""
    return subprocess.run(["git", "check-ignore", "-q", path], cwd=paths.ROOT).returncode == 0

def test_generated_big_and_private_files_stay_out_of_git():
    if not (paths.ROOT / ".git").exists(): pytest.skip("this copy isn't a git repository")
    for path in ("data/photos/labels.jsonl", "runs/mlflow.db", ".venv/pyvenv.cfg", "private/notes.md", "research/catalogue.zip",
                 "research/model/ident.pt", "site/public/library/index.json", "site/public/model/model.json", "site/public/samples/samples.json", "site/public/video/khatem.mp4"):
        assert ignored(path), path

def test_what_a_copy_needs_is_in_git():
    if not (paths.ROOT / ".git").exists(): pytest.skip("this copy isn't a git repository")
    for path in ("research/data/patterns.csv", "research/data/groups.json", "research/data/located.csv", "research/atlas/data.js",
                 "research/photoset.json", "site/public/results/results.json", "site/.env", "docs/media/steps.jpg"):
        assert (paths.ROOT / path).exists() and not ignored(path), path
