<div align="center">
  <p><strong>English</strong> · <a href="README.th.md" lang="th">ภาษาไทย</a></p>
  <img src="assets/cover.png" width="100%" alt="NZN-YT-DW" />
  <h1>NZN-YT-DW</h1>
  <p><strong>Download audio, video, and thumbnails from the links you choose</strong><br />Windows 10 / 11 x64 · Thai-language interface</p>
  <p>
    <a href="https://github.com/Ntdpz/NZN-YT-DW/releases/latest"><img src="https://img.shields.io/github/v/release/Ntdpz/NZN-YT-DW?style=for-the-badge&amp;label=Version&amp;color=ff6b6b" alt="Latest version" /></a>
    <a href="https://github.com/Ntdpz/NZN-YT-DW/releases"><img src="https://img.shields.io/github/downloads/Ntdpz/NZN-YT-DW/total?style=for-the-badge&amp;label=Downloads&amp;color=1dd1a1" alt="Total downloads" /></a>
  </p>
  <a href="https://github.com/Ntdpz/NZN-YT-DW/releases/latest"><img src="assets/btn-download-nzn.png" height="80" alt="Download the latest version" /></a>
  <p><a href="https://github.com/Ntdpz/NZN-YT-DW/releases">View all releases</a> · <a href="docs/USER_GUIDE.md">User guide (Thai)</a></p>
</div>

---

## Screenshots

<div align="center">
  <a href="docs/assets/yt-dw-nzn-home-light.png"><img src="docs/assets/yt-dw-nzn-home-light.png" width="240" alt="Link entry in light mode" /></a>
  <a href="docs/assets/yt-dw-nzn-home-dark.png"><img src="docs/assets/yt-dw-nzn-home-dark.png" width="240" alt="Link entry in dark mode" /></a>
  <a href="docs/assets/yt-dw-nzn-player-dark.png"><img src="docs/assets/yt-dw-nzn-player-dark.png" width="240" alt="Inline YouTube player" /></a>
</div>

The main screen guides you through three steps. The results panel shows each download's progress. On narrow windows, use the **ดาวน์โหลด** (Download) and **ผลดาวน์โหลด** (Results) tabs. The app follows the system light or dark theme.

## Features

- **Choose what to save.** Download video, audio, or a JPG thumbnail. Pick an available resolution or audio track, or use the time picker to save a segment.
- **Queue multiple videos.** Paste several links or select items from a playlist or channel. Run 1–4 jobs at once. Pending jobs stay paused after reopening the app until you resume the queue.
- **Preview and tag media.** Watch embeddable YouTube videos in the app. For supported audio formats, embed square artwork and available song metadata from YouTube Music links.

<details>
<summary>Supported formats and resolutions</summary>

| Output | Options |
| --- | --- |
| Video | MP4, MKV, WebM |
| Audio | MP3, M4A, AAC, WAV, FLAC, Opus, OGG/Vorbis, ALAC |
| Thumbnail | JPG |
| Resolution | Best available, 4K, 1440p, 1080p, 720p, 480p, 360p, subject to the source |

</details>

## Download and install on Windows

Choose one package for Windows 10 or 11 x64. Each includes the required runtime and media tools.

| Package | Setup |
| --- | --- |
| [Installer EXE](https://github.com/Ntdpz/NZN-YT-DW/releases/latest/download/YT-DW-Setup-x64.exe) | Run the installer, choose **Next → Install**, then open YT-DW from Start. |
| [Portable ZIP](https://github.com/Ntdpz/NZN-YT-DW/releases/latest/download/YT-DW-Windows-x64.zip) | Extract the ZIP and run `YT-DW.exe` in the extracted folder. Move the whole folder to relocate the app. |
| [Single-file EXE](https://github.com/Ntdpz/NZN-YT-DW/releases/latest/download/YT-DW-Single-x64.exe) | Save the EXE to Documents or Desktop and open it. The first launch may take a moment. |

Files go to your Windows **Downloads** folder by default. To change it, open **ตัวเลือก → เปลี่ยนที่เก็บไฟล์** (Options → Change download folder).

### macOS and Android

- **macOS** support for Apple Silicon on macOS 13 or later is in development. A tested DMG or ZIP is pending. See the [macOS guide](docs/MACOS_USER_GUIDE.md) and [build, test, and signing plan](docs/development/MACOS.md).
- **Android** is a separate [Kotlin/Compose prototype](android/README.md). It accepts pasted or shared links, queues MP4 and MP3 jobs, and saves output through MediaStore. The recorded checks cover an x86_64 emulator with 16 KB pages. Physical ARM64 device verification and distribution checks are pending. See the [Android test results](android/docs/RESULTS.md) and [tool feasibility notes](android/docs/FEASIBILITY.md).

## Update the Windows app

In v3.3.1, go to **ตัวเลือก → ตรวจสอบอัปเดต** (Options → Check for updates) to check YT-DW and yt-dlp. The app shows the current and available versions and offers the package that matches your installation. Choose **Update & restart** to download the package, verify its SHA-256 checksum, and restart in place. The portable ZIP edition restores its previous app files if the new version fails to launch.

In v3.2.3, the update control is at the bottom of the main screen. For a build without an update control, use the matching Windows download above.

## Use YT-DW

1. Paste a YouTube link into **วางลิงก์** (Paste link), one link per line for multiple videos, and choose **ถัดไป** (Next).
2. Choose audio, video, or a thumbnail, then select **ถัดไป**.
3. Review the format and destination, then choose **ดาวน์โหลด** (Download).

To trim a download, open **ตัวเลือก → ตั้งค่าเพิ่มเติม → เริ่มที่ / สิ้นสุดที่** (Options → Advanced settings → Start / End). Set the times with the HH:MM:SS wheels. By default, the app saves the full clip.

To embed artwork and song information, choose audio, select MP3, M4A, FLAC, or Opus under advanced settings, and enable **ฝังปกและข้อมูลเพลงลงในไฟล์ แบบ YouTube Music**. YouTube Music links generally provide more complete artist, album, and release-year information. Standard video links may use the channel name as the artist and omit album information.

To preview, open **ตัวเลือก → ดูตัวอย่างคลิป → เล่นวิดีโอ** (Options → Preview clip → Play video). You can expand, collapse, or close the player from the main screen.

## Frequently asked questions

- **Why is a job still queued?** If the queue is paused, open **จัดการรายการ → ดาวน์โหลดต่อ** (Manage queue → Resume downloads).
- **Can I download an entire playlist or channel?** Open **ตัวเลือก → เพลย์ลิสต์ / ช่อง** (Options → Playlist / Channel) and select entries from the first 50–500 items retrieved.
- **Why will a video fail to play or download?** Download availability depends on site support and access to the content. The inline player requires a YouTube video that allows embedding.
- **Where does conversion happen?** FFmpeg converts files on your device. Reading links and downloading media or thumbnails requires access to the source or its CDN. The inline player requires access to YouTube. Saved files can be opened locally.

Use YT-DW with content you have permission to download.

## Documentation

- [Full user guide (Thai)](docs/USER_GUIDE.md)
- [Run from source and build for Windows](docs/development/README.md)
- [Architecture](docs/architecture/README.md)
- [Test results](docs/development/TEST_RESULTS.md)
- [Third-party tools and license notices](THIRD_PARTY.md)
- [Security and privacy](SECURITY.md)

## Feedback

Report a bug or suggest a feature on GitHub. For bugs, include your app version and the message shown in the app. · [GitHub Issues](https://github.com/Ntdpz/NZN-YT-DW/issues)

---

<div align="center">
  <a href="https://github.com/Ntdpz"><img src="assets/signature-nzn.png" height="65" alt="NZN" /></a>
  <p><strong>Developed by NZN</strong></p>
</div>
