"""Validate the synthetic render produced by CI, without publishing it."""
import json
from pathlib import Path
import subprocess
import sys

video = Path(sys.argv[1])
assert video.stat().st_size > 1024
result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height',
                         '-show_entries', 'format=duration', '-of', 'json', str(video)],
                        check=True, capture_output=True, text=True)
data = json.loads(result.stdout)
assert any(s.get('codec_type') == 'video' and s.get('width') == 1080 and s.get('height') == 1920 for s in data['streams'])
assert any(s.get('codec_type') == 'audio' for s in data['streams'])
assert float(data['format']['duration']) > 0
print('Synthetic 1080x1920 video and music verified')
