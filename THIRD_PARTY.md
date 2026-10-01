# Third-party components

This source is provided with the application for inspection and modification. External tools run as separate executables.

- yt-dlp: https://github.com/yt-dlp/yt-dlp — source Unlicense; Windows bundled executable includes GPLv3+ components. See https://github.com/yt-dlp/yt-dlp/blob/master/THIRD_PARTY_LICENSES.txt.
- FFmpeg / ffprobe: Gyan full shared build 8.1.2. GPL build. Upstream source: https://ffmpeg.org/download.html. Build/source information: https://www.gyan.dev/ffmpeg/builds/. See the license and notices under vendor/tools/licenses (source) or tools/licenses (distributable). Preserve these notices when copying the portable folder.
- Deno: https://github.com/denoland/deno — MIT and third-party notices.
- PySide6 and Qt: https://doc.qt.io/qtforpython-6/licenses.html — LGPLv3/GPLv3/commercial, with dynamic Qt libraries shipped in _internal. Qt source: https://download.qt.io/official_releases/qt/. QtWebEngine includes Chromium notices. This application uses dynamic libraries; preserve their licensing notices and allow library replacement.
- Space Grotesk, Noto Sans Thai, JetBrains Mono: https://github.com/google/fonts — SIL Open Font License. Local font licenses included in assets/ui/fonts (source) or ui/fonts (distributable).
- PyInstaller: https://pyinstaller.org/ — GPL with exception for generated applications.

For redistribution, retain the source and license notices and fulfill each component's applicable source-offer and redistribution requirements. This document identifies sources; it is not a substitute for the component licenses.
