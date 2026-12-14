import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from production.accelerator_finish import assemble, frame_hashes


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class FinishTests(unittest.TestCase):
    def test_exact_video_and_reject_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); clips=[]
            for i,color in enumerate(('red','blue','green')):
                path=root/f'{i}.mp4'; size='160x90' if i<2 else '320x180'
                subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'color={color}:size={size}:rate=24','-frames:v','12','-c:v','libx264','-pix_fmt','yuv420p',str(path)],check=True)
                clips.append(path)
            out=root/'out.mp4'; result=assemble(clips[:2],out,[12,12])
            self.assertEqual(result['frame_count'],24)
            self.assertEqual(frame_hashes(out),frame_hashes(clips[0])+frame_hashes(clips[1]))
            self.assertFalse(result['video_reencoded'])
            with self.assertRaises(ValueError): assemble(clips,root/'bad.mp4')
            self.assertFalse((root/'bad.mp4').exists())
            with self.assertRaises(ValueError): assemble(clips[:2],root/'bad.mp4',[12,13])
            with self.assertRaises(ValueError): assemble(clips[:2],out)

    def test_audio_mix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); clip=root/'clip.mp4'; audio=root/'audio.wav'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=black:size=160x90:rate=24','-frames:v','24','-c:v','libx264',str(clip)],check=True)
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:duration=0.3',str(audio)],check=True)
            result=assemble([clip],root/'out.mp4',audio=audio)
            self.assertEqual(result['frame_count'],24)
            self.assertEqual(result['audio'],'operator_mix_unreviewed')
