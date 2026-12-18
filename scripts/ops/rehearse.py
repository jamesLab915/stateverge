"""Generate synthetic test signals only. Never reads inventory or imports an uploader."""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from agents.music_video_renderer import mux_music, probe_duration
from stateverge.media_identity import MediaIndex


def rehearse(directory):
    root = Path(directory).resolve()
    root.mkdir(mode=0o700, exist_ok=False)
    picture, sound, output = [root/p for p in ('test.mp4','test.wav','rehearsal.mp4')]
    for source,args,target in [
        ('testsrc2=size=1280x720:rate=24:duration=6',['-c:v','libx264','-threads','2','-pix_fmt','yuv420p'],picture),
        ('sine=frequency=440:sample_rate=48000:duration=6',['-c:a','pcm_s16le'],sound)]:
        subprocess.run(['ffmpeg','-nostdin','-v','error','-n','-f','lavfi','-i',source,*args,str(target)],
                       check=True,timeout=90)
    mux_music(picture,sound,output,{"music_volume":0.2})
    seconds = probe_duration(output)
    assert 5.9 < seconds < 6.1
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(output),
                    '-map','0:v','-map','0:a','-f','null','-'],check=True,timeout=60)
    conn = sqlite3.connect(root/'synthetic.sqlite')
    try:
        idx = MediaIndex(conn)
        key = idx.register(output,root,'synthetic test signal','TEST_ONLY')
        row = conn.execute("SELECT width,height,fps,video_fp,audio_fp FROM media_identity WHERE media_id=?",
                           (key,)).fetchone()
        assert row[:3] == (1280,720,24) and all(row[3:])
        assert idx.health(1)['available']==0
        assert key == 'sha256:'+hashlib.sha256(output.read_bytes()).hexdigest()
        return dict(seconds=seconds,media_id=key,width=row[0],height=row[1],fps=row[2],
                    fingerprints=[x.split(':')[0] for x in row[3:]],rights='TEST_ONLY',publish=False)
    finally:
        conn.close()


if __name__ == '__main__':
    print(json.dumps(rehearse(sys.argv[1])))
