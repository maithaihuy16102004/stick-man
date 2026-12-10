import json
import math
import struct
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from PIL import Image, ImageDraw
from ai_clip_studio.asset_shot_contract import compile_project
from ai_clip_studio.asset_shot_renderer import render


class AssetRenderTests(unittest.TestCase):
    def test_reject_missing_and_empty(self):
        with tempfile.TemporaryDirectory() as folder:
            for project in [{}, {'shots': [{'duration': 1, 'layers': [{'asset': 'missing'}]}]}]:
                with self.assertRaises(ValueError):
                    compile_project(project, Path(folder))

    def test_render_real_mp4(self):
        root = Path('output/asset_backend_proof').resolve()
        root.mkdir(parents=True, exist_ok=True)
        image = Image.new('RGBA', (400, 800))
        draw = ImageDraw.Draw(image)
        draw.ellipse((130, 30, 270, 170), fill='#f4d8ad', outline='black', width=8)
        draw.rounded_rectangle((150, 180, 250, 440), radius=45, fill='#e2ad36')
        for points in [(150,210,70,410),(250,210,330,350),(175,430,130,730),(225,430,290,730)]:
            draw.line(points, fill='#eef3fa', width=16)
        image.save(root/'character.png')
        with wave.open(str(root/'sound.wav'), 'wb') as sound:
            sound.setparams((1,2,24000,0,'NONE','not compressed'))
            sound.writeframes(b''.join(struct.pack('<h', int(4000*math.sin(2*math.pi*220*i/24000))) for i in range(48000)))
        project = {'fps': 24, 'assets': {'hero':'character.png'}, 'shots':[
            {'duration': 1, 'layers':[{'asset':'hero','position':[100,700],'end_position':[400,700]}]},
            {'duration': 1, 'background':'#344c60','layers':[{'asset':'hero','size':[600,1200],'position':[200,500]}]}]}
        (root/'project.json').write_text(json.dumps(project), encoding='utf-8')
        plan = render(project, root, root/'draft.mp4', root/'sound.wav')
        self.assertEqual(plan['total_frames'],48)
        self.assertEqual(plan['shots'][1]['start_frame'],24)
        probe = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(root/'draft.mp4')]))
        video = next(s for s in probe['streams'] if s['codec_type']=='video')
        self.assertEqual((video['width'],video['height']), (1080,1920))
        self.assertAlmostEqual(float(probe['format']['duration']),2,places=1)
        self.assertTrue(any(s['codec_type']=='audio' for s in probe['streams']))
        decoded = subprocess.check_output(['ffmpeg','-v','error','-i',str(root/'draft.mp4'),'-f','s16le','-ac','1','-vn','pipe:1'])
        self.assertGreater(max(abs(v[0]) for v in struct.iter_unpack('<h',decoded)),100)
        pixels = subprocess.check_output(['ffmpeg','-v','error','-i',str(root/'draft.mp4'),'-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','pipe:1'])
        self.assertGreater(max(pixels)-min(pixels),100)


if __name__ == '__main__':
    unittest.main()
