"""Compose Blender views and encode one silent H.264 step and its matching poster."""
import argparse
from pathlib import Path
import subprocess
from PIL import Image, ImageChops

def encode(frames, target, count):
    target.parent.mkdir(parents=True, exist_ok=True)
    cmd = ['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','960x540',
           '-r','24','-i','-','-an','-c:v','libx264','-crf','19','-preset','fast',
           '-pix_fmt','yuv420p','-movflags','+faststart',str(target.with_suffix('.mp4'))]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i in range(count):
            with Image.open(frames/f'{i:04}-main.png') as src:
                main = src.convert('RGB')
            # The overview must retain a clear margin on four sides in the actual raster.
            diff = ImageChops.difference(main,Image.new('RGB',main.size,main.getpixel((0,0))))
            box = diff.convert('L').point(lambda x:255 if x>18 else 0).getbbox()
            if box is None or min(box[0],box[1],main.width-box[2],main.height-box[3])<4:
                raise ValueError(f'{frames} frame {i}: clipped or empty overview: {box}')
            if main.width != 960:
                combined=Image.new('RGB',(960,540),'#cbd0d3')
                combined.paste(main,(0,0))
                with Image.open(frames/f'{i:04}-detail.png') as close:
                    assert main.width+4+close.width==960 and close.height==540
                    combined.paste(close,(main.width+4,0))
                main=combined
            if i==0:
                main.save(target.with_suffix('.webp'),quality=92)
            proc.stdin.write(main.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('Video encoding failed')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frames',type=Path)
    parser.add_argument('target',type=Path)
    parser.add_argument('count',type=int)
    args=parser.parse_args()
    encode(args.frames,args.target,args.count)
