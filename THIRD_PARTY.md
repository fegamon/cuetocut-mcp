# Dependencies and rights

The [MIT license](LICENSE) applies to this project's original source, examples and documentation. It does not waive third-party terms. This is a source distribution; no installers, wheels, media packs, proprietary fonts or runtime binaries are included.

| Component | Role | Terms and handling |
| --- | --- | --- |
| [Python](https://docs.python.org/3/license.html) | Windows interpreter | Install separately under Python's license. |
| [MCP Python SDK](https://pypi.org/project/mcp/1.30.0/) | Local stdio protocol | MIT. Installed via pip; its own notices remain with the package. |
| [Pydantic](https://pypi.org/project/pydantic/2.14.4/) | Input and project validation | MIT. Installed via pip. |
| [FFmpeg and ffprobe](https://ffmpeg.org/legal.html) | Media tools, invoked as separate processes | Build-dependent license. The tested Windows Essentials build with libx264 reports GPL version 3 or later. Install separately. Do not assume the project's MIT license covers any FFmpeg build. |
| [Windows typefaces](https://learn.microsoft.com/en-us/typography/fonts/font-faq) | Local text rendering | Georgia and Segoe UI are referenced by name only. Do not copy font files into the repository. Font fallback can change layout. |
| Browser / Node.js | Optional local Canvas authoring / optional JavaScript smoke test | Provided by the user. No package manager or third-party browser scripts are required. |

Pip resolves indirect dependencies under their own terms, including licenses other than MIT. Inspect the actual environment with `python -m pip inspect`, review installed license files and preserve all required notices if packaging dependencies. The automated full test downloads a checksum-pinned upstream FFmpeg archive into a disposable runner; it does not publish that archive.

Before distributing an installer, executable bundle, linked build or hosted product, independently review source-offer obligations, copyright notices, codec patents and local legal requirements. No patent clearance is implied. Users must obtain permission for input media, game recordings, fonts and any published outputs. Compatibility references do not imply sponsorship.
