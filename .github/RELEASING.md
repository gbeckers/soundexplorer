# Releasing Sound Explorer and Soundlab

Each package has its own version in its `pyproject.toml`. A GitHub release
publishes only the package named by its tag.

| Package | First tag in this repository | PyPI project |
| --- | --- | --- |
| Sound Explorer | `soundexplorer-v0.1.0` | `soundexplorer` |
| Soundlab | `soundlab-v0.2.0` | `soundlab` |

## Before the first release

1. Review the repository for public access and make it public before users
   follow the links from PyPI.
2. Create the GitHub environment `pypi`. Restrict deployments to the two
   release tag patterns `soundexplorer-v*` and `soundlab-v*`.
3. Configure [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/)
   for each project. Use a pending publisher for the new `soundexplorer`
   project and the existing project's publishing settings for `soundlab`.
   Both use owner `gbeckers`, repository `soundexplorer`, workflow filename
   `publish.yml` and environment `pypi`.
4. Release Sound Explorer first. Wait until pip can install it from PyPI
   before releasing Soundlab. The Soundlab release tests its GUI against
   the published dependency as well as the local wheel.

## For each release

1. Check the version and dependency ranges, review the changes and wait for
   CI to pass on the intended commit.
2. Choose **Actions → Prepare and publish packages → Run workflow** on
   the intended branch. This builds and tests both packages together and
   saves their archives as separate artifacts. Check that the publish job
   was skipped.
3. Create a tag of the form `<package>-v<version>` on that commit. Publish
   a GitHub release for the tag after reviewing the release notes.
   Publishing a regular release starts the PyPI upload after the build and
   tests succeed. Prereleases skip the upload.
4. Check the project page and install the released version in a fresh
   environment. For Soundlab, check the plain installation before adding
   the `gui` extra. Open a recording and verify playback and annotation.

A tag that matches neither package version fails the build. If publication
fails, check PyPI for existing files before retrying. Never reuse a version
for changed files.
