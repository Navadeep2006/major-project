"""Local, in-memory recognition. Call under the application lock."""
import base64
from functools import lru_cache
from io import BytesIO
from pathlib import Path

@lru_cache(maxsize=1)
def printed():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=4, inter_op_num_threads=1, text_score=0.3)

@lru_cache(maxsize=1)
def handwritten():
    from transformers import TrOCRProcessor, VisionEncoderDecoderModel
    folder=Path(__file__).parent/'models'/'handwriting'
    try:
        # Native SentencePiece avoids protobuf 7 conversion in Streamlit (protobuf <7).
        return (TrOCRProcessor.from_pretrained(folder,local_files_only=True,use_fast=False),
                VisionEncoderDecoderModel.from_pretrained(folder,local_files_only=True).eval())
    except (OSError,ValueError,ImportError) as exc:
        raise ValueError('Handwriting model unavailable. Run setup_handwriting.py first.') from exc

def read_page(data,page):
    from PIL import Image,ImageOps
    if data.startswith(b'%PDF'):
        import pypdfium2 as pdf
        try:
            with pdf.PdfDocument(data) as doc:
                if not 1<=page<=len(doc):
                    raise ValueError()
                sheet=doc[page-1]
                w,h=sheet.get_size()
                if min(w,h)<=0:raise ValueError()
                return sheet.render(scale=2200/max(w,h)).to_pil().convert('RGB'),len(doc)
        except Exception as exc:
            raise ValueError('Choose a valid page in an unlocked PDF.') from exc
    try:
        with Image.open(BytesIO(data),formats=['JPEG','PNG','WEBP']) as im:
            if im.width*im.height>36000000:raise ValueError()
            im.thumbnail((2400,2400))
            return ImageOps.exif_transpose(im).convert('RGB'),1
    except Exception as exc:
        raise ValueError('Use a JPEG, PNG or WebP photo up to 36 megapixels, or a PDF.') from exc

def prescription_lines(im):
    import numpy as np
    boxes,_=printed()(np.asarray(im)[:,:,::-1].copy(),use_rec=False,use_cls=False)
    if boxes is None:return []
    rows=[]
    for box in sorted(boxes,key=lambda b:np.mean(b,axis=0)[1]):
        x,y=map(int,np.min(box,axis=0))
        r,b=map(int,np.max(box,axis=0))
        if b-y<4 or r-x<3:continue
        if rows:
            left,top,right,bottom=rows[-1]
            overlap=min(bottom,b)-max(top,y)
            if overlap>=0.5*min(b-y,bottom-top):
                rows[-1]=(min(left,x),min(top,y),max(right,r),max(bottom,b))
                continue
        rows.append((x,y,r,b))
    result=[]
    for x,y,r,b in rows:
        pad=max(2,(b-y)//8)
        result.append((max(0,x-pad),max(0,y-pad),min(im.width,r+pad),min(im.height,b+pad)))
    return result

def scan(data,page,mode):
    im,total=read_page(data,page)
    preview=BytesIO()
    im.save(preview,'JPEG',quality=90)
    uncertain=[]
    regions=[]
    if mode in ('hand','rx'):
        import torch
        regions=prescription_lines(im) if mode=='rx' else [(0,0,*im.size)]
        lines=[]
        if regions:
            processor,model=handwritten()
            with torch.inference_mode():
                for start in range(0,len(regions),4):
                    batch=[im.crop(rect) for rect in regions[start:start+4]]
                    pixels=processor(images=batch,return_tensors='pt').pixel_values
                    ids=model.generate(pixels,max_new_tokens=90)
                    lines.extend(s.strip() or '[unclear]' for s in processor.batch_decode(ids,skip_special_tokens=True))
        text='\n'.join(lines)
    else:
        import numpy as np
        boxes,_=printed()(np.array(im)[:,:,::-1].copy())
        rows=[]
        for box,word,score in sorted(boxes or [],key=lambda item:sum(y for x,y in item[0])/4):
            y=sum(y for x,y in box)/4
            if not rows or y-rows[-1][0]>max(4,abs(box[2][1]-box[0][1])*0.5):
                rows.append((y,[]))
            rows[-1][1].append((box[0][0],word))
            if score<0.85:uncertain.append(word)
        text='\n'.join('\t'.join(word for x,word in sorted(row)) for _,row in rows)
    return dict(text=text,regions=regions,uncertain=uncertain,pages=total,preview=base64.b64encode(preview.getvalue()).decode())
