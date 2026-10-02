# Third-party components

This source is provided with the application for inspection and modification. External tools run as separate executables.

- yt-dlp: https://github.com/yt-dlp/yt-dlp — source Unlicense; Windows bundled executable includes GPLv3+ components. See https://github.com/yt-dlp/yt-dlp/blob/master/THIRD_PARTY_LICENSES.txt.
- FFmpeg / ffprobe: Gyan full shared build 8.1.2. GPL build. Upstream source: https://ffmpeg.org/download.html. Build/source information: https://www.gyan.dev/ffmpeg/builds/. See the license and notices under vendor/tools/licenses (source) or tools/licenses (distributable). Preserve these notices when copying the portable folder.
- Deno: https://github.com/denoland/deno — MIT and third-party notices.
- PySide6 and Qt: https://doc.qt.io/qtforpython-6/licenses.html — LGPLv3/GPLv3/commercial, with dynamic Qt libraries shipped in _internal. Qt source: https://download.qt.io/official_releases/qt/. QtWebEngine includes Chromium notices. This application uses dynamic libraries; preserve their licensing notices and allow library replacement.
- Space Grotesk, Noto Sans Thai, JetBrains Mono: https://github.com/google/fonts — SIL Open Font License. Local font licenses included in assets/ui/fonts (source) or ui/fonts (distributable).
- PyInstaller: https://pyinstaller.org/ — GPL with exception for generated applications.

For redistribution, retain the source and license notices and fulfill each component's applicable source-offer and redistribution requirements. This document identifies sources; it is not a substitute for the component licenses.

## macOS preparation (not yet a distributed release)

The macOS lock is `vendor/macos-dependencies.json`. yt-dlp 2026.08.19 uses the unpackaged universal macOS ZIP, including Python/OpenSSL and third-party notices, so nested native code can be signed. Deno 2.9.5 uses the official arm64 archive and its tracked MIT notice. Source checksum matching is not a license or advisory clearance.

FFmpeg 8.1.3 is prepared for a local arm64 static build with GPL/version3, x264 (GPL-2.0-or-later), libvpx 1.16.0 (BSD), LAME 3.100 (LGPL), Opus 1.6.1 (BSD), Ogg 1.3.6 (BSD) and Vorbis 1.3.7 (BSD). Sources, configure flags and hashes are retained; source COPYING/LICENSE/AUTHORS notices are copied into tools/licenses. No nonfree codecs are enabled. The final configured binary license, codec capabilities and corresponding source distribution must be reviewed before release. Do not replace those requirements with a link or a source-offer claim that has not been fulfilled.

The bundle must retain PySide6/Shiboken/Qt and Chromium notices, dynamic Qt libraries and the source/replacement rights required by their licenses. Signing should be reproducible by users replacing libraries; this release is outside the Mac App Store. Review Deno/V8 and yt-dlp bundled dependency notices and all source/signature obligations before publishing. No Mac license-compliance or notarization completion is claimed yet.
