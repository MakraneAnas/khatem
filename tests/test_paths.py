from khatem import paths


def test_research_and_spec_are_in_the_repository():
    assert (paths.RESEARCH / "README.md").exists()
    assert (paths.ROOT / "docs/superpowers/specs/2026-12-09-khatem-design.md").exists()


def test_generated_and_private_folders_stay_out_of_git():
    ignored = (paths.ROOT / ".gitignore").read_text().splitlines()
    for line in ("data/", "runs/", ".venv/", "private/", "research/catalogue.zip"):
        assert line in ignored
