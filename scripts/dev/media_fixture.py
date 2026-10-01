"""Create synthetic local test media; no saved YouTube download is required."""
from pathlib import Path
import subprocess, sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'src'))
from yt_dw.services.downloader import find_tool, FLAGS

def sample_video():
    output = ROOT/'build/test-results/fixtures/sample.mp4'
    output.parent.mkdir(parents=True, exist_ok=True)
    if not output.exists():
        subprocess.run([find_tool('ffmpeg'), '-v','error','-y','-f','lavfi','-i',
                        'testsrc2=size=1280x720:rate=24','-f','lavfi','-i',
                        'sine=frequency=440:sample_rate=44100','-t','12',
                        '-c:v','libx264','-preset','fast','-crf','12',
                        '-c:a','aac', str(output)], check=True, creationflags=FLAGS)
    return output

if __name__ == '__main__': print(sample_video())
