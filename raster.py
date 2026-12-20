# Copyright 2026 aeoux5. Licensed under the Apache License, Version 2.0.
"""Render one small view inside the task, using the available local packages."""
import io
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

EDGE = 1900


def bounds(size, box):
    w,h=size
    a,b,c,d=box
    return (math.floor(w*a),math.floor(h*b),math.ceil(w*c),math.ceil(h*d))


def image_part(path, page, box):
    from PIL import Image, ImageOps
    with Image.open(path) as im:
        im.seek(page-1)
        if im.width*im.height>39000000:
            raise ValueError("Image too large. Use a PDF page or inspect by coordinates.")
        src=ImageOps.exif_transpose(im)
        clipped=src.crop(bounds(src.size,box))
        clipped.thumbnail((EDGE,EDGE))
        if "A" in clipped.getbands() or "transparency" in clipped.info:
            rgb=Image.new("RGB",clipped.size,"white")
            rgba=clipped.convert("RGBA")
            rgb.paste(rgba,(0,0),rgba.getchannel("A"))
            return rgb
        return clipped.convert("RGB")


def pdf_part(path, page, box):
    try:
        import pymupdf as fitz
    except ImportError:
        try:
            import fitz
        except ImportError:
            fitz=None
    if fitz is not None and hasattr(fitz,"open"):
        with fitz.open(path) as doc:
            if not 1<=page<=len(doc):
                raise ValueError("Page is outside the document.")
            p=doc[page-1]
            w,h=p.rect.width,p.rect.height
            a,b,c,d=box
            clip=fitz.Rect(a*w,b*h,c*w,d*h)
            scale=min(15.,EDGE/max(clip.width,clip.height))
            pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),clip=clip,
                             colorspace=fitz.csRGB,alpha=False)
            if not 0<max(pix.width,pix.height)<=EDGE+2:
                raise ValueError("Invalid page dimensions.")
            if hasattr(pix,"pil_image"):return pix.pil_image().convert("RGB")
            from PIL import Image
            return Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
    exe=shutil.which("pdftoppm")
    if not exe:raise ImportError("No PDF renderer.")
    # An entire page is rasterized only in this fallback path.
    side=min(4800,math.ceil(EDGE/max(box[2]-box[0],box[3]-box[1])))
    run=subprocess.run([exe,"-f",str(page),"-l",str(page),"-singlefile","-cropbox",
                        "-scale-to",str(side),"-png",str(path)],
                       timeout=41,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                       check=True,stdin=subprocess.DEVNULL)
    return image_part(io.BytesIO(run.stdout),1,box)


def field(path,page,crop):
    source=Path(path)
    if (not source.is_absolute() or source.resolve(strict=True)!=source or
        not source.is_file() or source.stat().st_size>192*1024**2):
        raise ValueError("Use an ordinary project file up to 192 MiB.")
    func=pdf_part if source.suffix.lower()==".pdf" else image_part
    view=func(source,page,crop)
    for q in (90,81,72):
        buf=io.BytesIO()
        view.save(buf,"JPEG",quality=q,subsampling=0)
        if 256<buf.tell()<2400000:return buf.getvalue()
    raise ValueError("Try a smaller crop.")


if __name__=="__main__":
    try:
        result=field(**json.loads(sys.argv[1]))
        fd,out=tempfile.mkstemp(prefix="caliper-view-",suffix=".jpg",dir="/tmp")
        try:
            with os.fdopen(fd,"wb") as stream:
                stream.write(result)
        except BaseException:
            os.unlink(out)
            raise
        print("VIEW_FILE "+out)
    except ImportError:
        print("VIEW_ERROR No suitable renderer. Use survey, page text or other project tools.")
    except (IndexError,EOFError,FileNotFoundError):
        print("VIEW_ERROR Check the project filename and page number.")
    except Exception:
        print("VIEW_ERROR Rendering failed. Inspect the file format and try local tools.")
