"""黑白题图。只接受数据和绘图原语，无外部文件引用或表达式求值。"""
import math
import os
from pathlib import Path
import re
from solve import require

def font_for(label,px):
    from PIL import ImageFont
    cjk=bool(re.search(r'[\u3400-\u9fff]',label))
    root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
    candidates=[root/"msyh.ttc",root/"simsun.ttc","/System/Library/Fonts/PingFang.ttc",
                "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc","NotoSansCJK-Regular.ttc"]
    if not cjk:
        candidates=[root/"times.ttf","DejaVuSans.ttf","/System/Library/Fonts/Supplemental/Times New Roman.ttf"]+candidates
    for path in candidates:
        try:
            return ImageFont.truetype(str(path),px)
        except OSError:
            pass
    raise ValueError("找不到适用字体。请提供本地字体或改用其他制图工具，不能省图")

def render(spec,width):
    from PIL import Image,ImageDraw
    require(3<=width<=16.6,"自动绘图宽度用 3 至 16.6 cm")
    w,h=spec.get("size",[400,180])
    require(all(type(x) is int and 50<=x<=1800 for x in (w,h)) and width*h/w<=18,"画布或纵横比不适合 A4")
    scale=max(1,round(width*150/w,3))
    image=Image.new("L",(round(w*scale),round(h*scale)),255)
    draw=ImageDraw.Draw(image)
    def pt(x,y):
        require(0<=x<w and 0<=y<h,"绘图点超出画布")
        return round(x*scale),round(y*scale)
    def line(x1,y1,x2,y2,style="line"):
        a,b=pt(x1,y1),pt(x2,y2)
        dx,dy=x2-x1,y2-y1
        size=math.hypot(dx,dy)
        require(size>0,"线段长度为零")
        if style=="dash":
            for j in range(0,math.ceil(size),8):
                u,v=j/size,min(1,(j+4)/size)
                draw.line([pt(x1+dx*u,y1+dy*u),pt(x1+dx*v,y1+dy*v)],0,max(1,round(scale)))
            return
        draw.line([a,b],0,max(2,round(scale*1.45)))
        if style=="arrow":
            x,y=dx/size,dy/size
            draw.polygon([b,pt(x2-9*x+3*y,y2-9*y-3*x),pt(x2-9*x-3*y,y2-9*y+3*x)],0)
    labels=[]
    def label(x,y,text,sz=15):
        text=str(text)
        require(text.strip() and 8<=sz<=60,"题图文字或字号无效")
        require(sz*width*72/(w*2.54)>=7,"实印字号小于 7 pt，请加大图宽或字号")
        font=font_for(text,round(scale*sz))
        xy=pt(x,y)
        rect=draw.textbbox(xy,text,font=font,anchor="mm")
        a,b,c,d=rect
        require(a>=0 and b>=0 and c<image.width and d<image.height,"图中文字越界 "+text)
        for (l,t,r,k),name in labels:
            require(c<=l or a>=r or d<=t or b>=k,"标签重叠 "+name+" / "+text)
        labels.append((rect,text))
        draw.text(xy,text,font=font,fill=0,anchor="mm")
    if "plot" in spec:
        p=spec["plot"]
        xs,ys=p["xticks"],p["yticks"]
        require(all(len(z)>=2 and all(a<b for a,b in zip(z,z[1:])) for z in (xs,ys)),"刻度应递增")
        x0,y0,x1,y1=53,h-35,w-76,36
        require(x1-x0>=100 and y0-y1>=50,"图线画布过小")
        def project(x,y):
            require(xs[0]<=x<=xs[-1] and ys[0]<=y<=ys[-1],"数据点超出刻度范围")
            return x0+(x-xs[0])*(x1-x0)/(xs[-1]-xs[0]),y0-(y-ys[0])*(y0-y1)/(ys[-1]-ys[0])
        # 跨零图的轴穿过物理零点，数值在图框外，避免遮挡过零曲线。
        origin_x=0 if xs[0]<=0<=xs[-1] else xs[0]
        origin_y=0 if ys[0]<=0<=ys[-1] else ys[0]
        ox,oy=project(origin_x,origin_y)
        if xs[0]<0<xs[-1] and 0 not in xs:
            xs=sorted(xs+[0])
        if ys[0]<0<ys[-1] and 0 not in ys:
            ys=sorted(ys+[0])
        line(x0,oy,x1+13,oy,"arrow")
        line(ox,y0,ox,y1-12,"arrow")
        label(ox,11,p["x_y"][1])
        label(w-32,oy,p["x_y"][0])
        for x in xs:
            u,v=project(x,ys[0])
            if oy!=v:
                line(u,oy,u,oy+4)
            else:
                line(u,v,u,v+4)
            label(u,v+15,x,13)
        for y in ys:
            u,v=project(xs[0],y)
            if ox!=u:
                line(ox-4,v,ox,v)
            else:
                line(u-4,v,u,v)
            if y!=0 or xs[0]!=0 or ys[0]!=0:
                label(u-21,v,y,13)
        pts=[project(*p0) for p0 in p["points"]]
        require(len(pts)>=2 and p["mode"] in ("line","dots"),"指定 line 折线或 dots 散点及至少两点")
        if p["mode"]=="line":
            for a,b in zip(pts,pts[1:]):
                line(*a,*b)
        for x,y in pts:
            draw.ellipse([pt(x-2.6,y-2.6),pt(x+2.6,y+2.6)],fill=0)
    for op,*args in spec.get("marks",[]):
        if op in ("line","dash","arrow"):
            line(*args,style=op)
        elif op=="text":
            label(*args)
        elif op in ("rect","circle","dot","arc"):
            if op=="rect":
                a,b,c,d=args
            else:
                x,y,r=args[:3]
                a,b,c,d=x-r,y-r,x+r,y+r
            bounds=[pt(a,b),pt(c,d)]
            pen=max(2,round(scale*1.45))
            if op=="arc":
                draw.arc(bounds,args[3],args[4],fill=0,width=pen)
            else:
                func=draw.rectangle if op=="rect" else draw.ellipse
                func(bounds,outline=0,width=pen,fill=0 if op=="dot" else None)
        else:
            raise ValueError("不支持的绘图原语 "+str(op))
    require(labels and image.getextrema()[0]<100,"图中需要明确标注")
    return image

def generate(job,doc,existing=False):
    # 只创建尚不存在的图。改图后用新文件名，绝不覆盖已有题图。
    for q in doc["questions"]:
        for role in ("student","teacher"):
            for block in q.get(role,[]):
                if not isinstance(block,dict) or "drawing" not in block:
                    continue
                f=(job/block["image"]).resolve()
                require(job in f.parents and f.suffix.lower()==".png","自动作图仅可写任务目录内 PNG")
                try:
                    im=render(block["drawing"],float(block.get("width",8)))
                    f.parent.mkdir(parents=True,exist_ok=True)
                    if f.exists():
                        from PIL import Image,ImageChops
                        with Image.open(f) as old:
                            require(im.size==old.size and not ImageChops.difference(im,old.convert("L")).getbbox(),
                                    "原图和作图数据不同，修订图请改用新文件名")
                    else:
                        require(not existing,"原题图已变化，请重跑 blind")
                        with f.open("xb") as fp:
                            im.save(fp,format="PNG",dpi=(360,360))
                except (TypeError,ValueError,KeyError,IndexError) as exc:
                    raise ValueError(f"第 {q['id']} 题 {f.name} "+str(exc)) from exc

def pixels(job,doc):
    from PIL import Image
    for q in doc["questions"]:
        for role in ("student","teacher"):
            for b in q[role]:
                if not isinstance(b,dict) or "image" not in b:
                    continue
                tag=f"第 {q['id']} 题 {b['image']}"
                with Image.open(job/b['image']) as im:
                    width=float(b.get("width",8))
                    require(im.format in ("PNG","JPEG") and im.width*im.height<40000000,tag+" 格式或尺寸异常")
                    require(0<width<=16.6 and im.width*2.54/width>=180 and im.height>=80,tag+" 像素不足，请重绘为至少 180 dpi")
                    rgba=im.convert("RGBA")
                    gray=Image.new("L",im.size,255)
                    gray.paste(rgba.convert("L"),mask=rgba.getchannel("A"))
                    ink=gray.point(lambda x: 255 if x<175 else 0)
                    ratio=ink.histogram()[255]/(im.width*im.height)
                    require(.001<=ratio<=.80,tag+" 空白、全黑或对比度不足")
                    l,t,r,d=ink.getbbox()
                    require((r-l)>=im.width*.15 and (d-t)>=im.height*.10,tag+" 图形占幅过小")

