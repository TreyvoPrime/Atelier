import shutil
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from studio.accelerator_v3 import Cache,digest,run_job,compare
from production.accelerator_v3 import encode,verify_clip,encoder_identity


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class MediaTests(unittest.TestCase):
    def test_full_sequence_and_repeat(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache=Cache(tmp); job=digest('fixture'); encoder=encoder_identity()
            def render(n,f,p): Image.new('RGB',(64,48),(f*10,20,30)).save(p)
            kwargs=dict(fps=24,size=(64,48),encoder=encoder,render=render,encode=encode,verify_clip=verify_clip)
            a=run_job(cache,job,[('a',1,6),('b',7,6)],max_renders=12,**kwargs)
            b=run_job(cache,job,[('a',1,6),('b',7,6)],max_renders=0,**kwargs)
            self.assertEqual((a['render_calls'],a['encode_calls']),(12,2))
            self.assertEqual((b['render_calls'],b['encode_calls']),(0,0))
            self.assertTrue(compare(a,b)['exact_pixels'])
            self.assertEqual([s['clip_sha256'] for s in a['shots']],[s['clip_sha256'] for s in b['shots']])
            for s in b['shots']: self.assertEqual(verify_clip(Path(s['clip']),6,24,(64,48))['frames'],6)


if __name__=='__main__': unittest.main()
