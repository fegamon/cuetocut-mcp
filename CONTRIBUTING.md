# Contributing

Submit **pull requests from a fork into `main`**. Only the personal repository owner may use an upstream working branch. Every change requires a PR and a passing `PR gate`; community changes also require independent approval. Do not request upstream write access. Open an issue before a substantial redesign so scope and compatibility can be discussed first. Read the [code of conduct](CODE_OF_CONDUCT.md) and [security policy](SECURITY.md).

## Prepare and test

Use Windows and Python 3.10 or later. Follow [the README](README.md) to create an isolated environment, install the pinned dependencies and verify the FFmpeg/ffprobe binaries. Do not commit executables, fonts, recordings, generated output, virtual environments or local host configuration.

```powershell
python -B -m unittest tests.test_policy -v
python -B -m unittest tests.test_project.Projects.test_boundaries tests.test_server tests.test_studio.Schema -v
python -B -m unittest discover -v
```

Run these with the activated environment. The first command is standard-library-only. The second needs project dependencies but no FFmpeg. The full suite needs verified FFmpeg/ffprobe at the documented local paths. Tests create temporary media; they must never capture a contributor's desktop, camera, microphone or running game automatically. Hardware-specific capture requires explicit local consent and a separate manual check.

Add a failing deterministic test before fixing behavior when practical, then run it again after the fix. Preserve existing commands and project-file compatibility. Use English for code, documentation and user-facing messages. Keep changes focused, readable and free of unrelated formatting. Use Conventional Commit subjects, such as `fix: validate scene timing`. No additional contributor agreement is required; contributions use the repository's MIT license. Only submit work you have the right to share.

## Submit a community pull request

1. Fork this repository with GitHub's Fork button, create a descriptive branch in your fork, and commit there. Configure your own commit identity and review the history you intend to make public; this project does not prescribe or collect an address.
2. Run the relevant local tests. Remove personal paths, credentials, private material and unrelated metadata from code, logs, screenshots, media and commits.
3. Open a PR from your fork into upstream `main`, fill in the template and describe observable behavior and verification. Start as a draft if it is not ready for review.
4. A maintainer may need to approve the workflow after inspecting the changes. Docs-only and draft PRs get a small policy check, not render tests. Ready code PRs get a lightweight Windows check. Mark the PR ready for review to request that check.
5. Address review feedback in the same fork branch. New commits cancel obsolete CI runs. Never use commit-message CI-skip directives on a ready PR: they can leave the required check pending.

The required `PR gate` is not proof of correct rendering. Maintainers run or request the manual full Windows suite when renderer, timing, capture, filesystem, dependencies, MCP or workflow behavior changes. A passing old run does not cover later commits. See [maintainer operations](docs/maintainers.md) for the exact workflow and limitations.

## Reports

For ordinary bugs, use the bug form with a minimal synthetic reproduction and redacted output. Suggest features through the feature form. Do not attach private media or expose an exploit publicly; use [private security reporting](SECURITY.md) for vulnerabilities. For conduct concerns, follow the code of conduct rather than posting identifying details publicly.
