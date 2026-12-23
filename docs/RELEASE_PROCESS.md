# Release a version

A tag publishes the package. Everything before the tag goes through a pull request.

1. Open a pull request that
   - sets the version in `pyproject.toml` and `src/semantic_scholar_mcp/__init__.py`, and runs
     `uv lock`,
   - renames `[Unreleased]` in `CHANGELOG.md` to `[X.Y.Z] - YYYY-MM-DD`, puts an empty
     `[Unreleased]` above it, and updates the links at the end.
2. Merge it when the checks pass.
3. Tag the merge commit:

   ```bash
   git switch main && git pull
   git tag -a vX.Y.Z -m "vX.Y.Z"
   git push origin vX.Y.Z
   ```

   `auto-release.yml` creates the GitHub release with the notes of this version from
   `CHANGELOG.md`. It then starts `release.yml`, which builds the package, starts it on the
   oldest and the newest Python, and sends it to PyPI.
4. Install the published version in a new environment:

   ```bash
   uv run --isolated --no-project --refresh --with semantic-scholar-mcp==X.Y.Z tests/smoke_test.py
   ```

## Choose the number

The project follows [Semantic Versioning](https://semver.org/). Before 1.0.0, raise the minor
number when a call that worked can now be refused or answered differently, and the patch
number for everything else.

## When something goes wrong

- The GitHub release exists but PyPI has no package: run
  `gh workflow run release.yml --ref vX.Y.Z -f tag_name=vX.Y.Z`.
- The published version does not work: yank it on PyPI, and release the correction under the
  next number. PyPI never accepts the same number twice.
