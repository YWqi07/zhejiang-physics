"""比对作图约束与从最终页面独立读回的物理量。不做图像识别。"""
import math
import re
from solve import require, fact, content

def coverage(doc):
    """在学生题面逐题检查，表格、解析图和空图题均不能计数。"""
    counts={}
    captions=set()
    for q in doc["questions"]:
        tag="第 "+str(q["id"])+" 题"
        blocks=q["student"]
        pics=[b for b in blocks if isinstance(b,dict) and b.get("image")]
        require(pics,tag+" 学生题面缺物理图。请绘图，数据表、解析图与文字不能代替题图")
        body="\n".join(t for t in blocks if isinstance(t,str))
        if re.search("两个独立实验|两[个项组]实验|实验[一甲].*实验[二乙]",body,re.S):
            require(len(pics)>=2,tag+" 两组实验各需对应物理图")
        counts[str(q["id"])]=len(pics)
        for b in pics:
            require(not ("table" in b or "text" in b),tag+" 题图应为单独块")
            plan=b.get("figure",{})
            cite=plan.get("cue","")
            require(isinstance(cite,str) and "图" in cite and len(cite)>=2 and cite in body,tag+" figure.cue 引用正文中的图示短语，例如“如图甲”")
            caption=b.get("caption","").strip()
            require(caption and caption not in captions,tag+" 学生图题不能为空或重名")
            captions.add(caption)
            fact(plan.get("use"),tag+" 说明学生从图中读取的量或约束及用途")
            if "drawing" in b and "plot" in b["drawing"]:
                data=b["drawing"]["plot"]
                require(plan["kind"]=="plot" and plan["axes"]==data["x_y"] and
                        all(pt in data["points"] for pt in plan["points"]),tag+" 作图数据与核对点不符")
    return counts

def nodes(groups):
    require(isinstance(groups,list) and groups,"逐节点列出端子")
    net={}
    for i,g in enumerate(groups):
        require(isinstance(g,str) and g.split(),"节点不能为空")
        for terminal in g.split():
            require(terminal not in net,"端子重复 "+terminal)
            net[terminal]=i
    return {frozenset(k for k,v in net.items() if v==i) for i in range(len(groups))}

def circuit(plan,seen):
    expected=nodes(plan["nets"])
    require(expected==nodes(seen),"实读节点与设计不符，核对缺线、短接和跨线接点")
    # 元件按端子对表示。合闸导线并入节点，断开开关不建边。
    at={t:i for i,g in enumerate(expected) for t in g}
    edges={}
    for key,pair in plan["devices"].items():
        a,b=pair.split()
        require(a in at and b in at and a!=b,"端子缺失 "+key)
        edges[key]=at[a],at[b]
    required=plan["loop"]
    require(isinstance(required,list) and required,"须列出至少一件应处于闭路的元件")
    for k in required:
        a,b=edges[k]
        require(a!=b,k+" 被短接")
        reached={a}
        for _ in range(len(expected)):
            for key,(x,y) in edges.items():
                if key!=k and (x in reached or y in reached):
                    reached.update((x,y))
        require(b in reached,k+" 不在闭合回路中")

def vec(p):
    require(isinstance(p,list) and len(p)==2 and all(type(n) in (float,int) and math.isfinite(n) for n in p),
            "坐标须为两个有限数")
    return p

def sub(p,q):
    x,y=vec(p)
    a,b=vec(q)
    return [x-a,y-b]

def unit(p):
    x,y=vec(p)
    r=math.hypot(x,y)
    require(r>0 and math.isfinite(r),"方向或半径无效")
    return x/r,y/r

def dot(a,b):
    return a[0]*b[0]+a[1]*b[1]

def arc(plan,seen):
    # 数学坐标，turn=+1 表示左转。三点只可从等比例最终图读取。
    v=unit(seen["v"])
    require(dot(v,unit(plan["v"]))>=math.cos(math.radians(3)),"入射速度方向不符")
    a=sub(seen["start"],seen["center"])
    b=sub(seen["end"],seen["center"])
    x,y=unit(a)
    u,w=unit(b)
    turn=plan["turn"]
    require(turn in (-1,1) and 0<plan["angle"]<=360,"弯曲方向或偏转角无效")
    require(dot(v,(-turn*y,turn*x))>=math.cos(math.radians(3)),"入射不相切或弯曲方向错误")
    require(math.isclose(math.hypot(*a),math.hypot(*b),rel_tol=0.04),"两端半径不同")
    angle=math.degrees(math.atan2(turn*(x*w-y*u),x*u+y*w))%360
    require(abs((angle-plan["angle"]+180)%360-180)<=3,"落点与偏转角不符")

def frame(plan,seen):
    v=unit(seen["v"])
    require(dot(v,unit(plan["v"]))>=math.cos(math.radians(3)),"运动方向与题意不同")
    corners=seen["points"]
    require(len(corners)==4,"须读出四个顶点及字母")
    projection={k:dot(vec(p),v) for k,p in corners.items()}
    hi,lo=max(projection.values()),min(projection.values())
    first={k for k,x in projection.items() if hi-x<=0.03*(hi-lo)}
    require(hi>lo and len(first)==2 and first==set(plan["first"]),"最先进入的是 "+",".join(sorted(first))+"，核查起止边")

def compare(plan,seen):
    kind=plan["kind"]
    if kind=="circuit":
        circuit(plan,seen)
    elif kind=="arc":
        arc(plan,seen)
    elif kind=="frame":
        frame(plan,seen)
    elif kind=="plot":
        axes=plan["axes"]
        pts=plan["points"]
        require(len(axes)==2 and all(isinstance(z,str) and z.strip() for z in axes) and
                seen["axes"]==axes,"坐标量或单位不符")
        require(len(pts)>=2 and len({tuple(vec(v)) for v in pts})==len(pts),"至少给两个不同核对点")
        require(len(seen["points"])==len(pts) and all(vec(x)==vec(y) for x,y in zip(pts,seen["points"])),
                "读图坐标与预设不符，复核刻度、正负号和拐点")
    elif kind=="instrument":
        require(plan["unit"] and plan["unit"]==seen["unit"],"读数单位不符")
        step=plan["step"]
        tol=plan.get("tolerance",0)
        require(step>0 and seen["step"]==step and 0<=tol<=step/2,"分度或估读容差不符")
        require(math.isclose(plan["reading"],seen["reading"],abs_tol=tol,rel_tol=0),"仪表读数不符")
    else:
        require(kind=="other","图类型不支持")
        fact(plan["expect"],"图的设计依据")
        fact(seen,"从成图独立读出的事实")

def figures(doc,roles):
    for q in doc["questions"]:
        for role in roles:
            i=0
            for b in q[role]:
                if not isinstance(b,dict) or "image" not in b:
                    continue
                i+=1
                key=f"{role}-{q['id']}-{i}"
                require("figure" in b,key+" 缺少 figure 物理约束，见 references/proof.md")
                yield key,role,b["figure"]

def template(doc,roles):
    result={}
    student={str(q["id"]):content(q["student"]) for q in doc["questions"]}
    for key,role,plan in figures(doc,roles):
        kind=plan["kind"]
        if kind=="circuit":
            circuit(plan,plan["nets"])
        elif kind in ("arc","frame"):
            unit(plan["v"])
            if kind=="frame":
                require(len(set(plan["first"]))==2,key+" 前沿须有两个顶点")
            else:
                require(plan["turn"] in (-1,1) and 0<plan["angle"]<=360,key+" 核对转向及角度")
            s=re.sub(r"\s+","",student[key.split("-")[1]])
            if kind=="frame":
                edge=re.search(r"(?:从|当|在线框的?)?([A-Za-z]{2})边刚(?:进入|进|穿入).{0,18}(?:完全|全部)进入",s)
                if edge:
                    require(set(edge[1])==set(plan["first"]),key+" 题文的入场起始边与预计前沿不一致")
            elif re.search(r"偏转半周|偏转180°|运动半周",s):
                require(plan["angle"]==180,key+" 题面半周与设计偏角不同")
        elif kind in ("instrument","plot"):
            compare(plan,plan)
        else:
            require(kind=="other",key+" 未定义图类")
            fact(plan["expect"],key+" 图中应成立的物理关系")
        seen={"circuit":[],"arc":{"start":[],"center":[],"end":[],"v":[]},"frame":{"points":{},"v":[]}}
        seen.update(plot={"axes":[],"points":[]},instrument={"step":None,"unit":"","reading":None})
        result[key]={"page":"","read":seen.get(kind,""),"evidence":""}
    return result

def validate(doc,roles,pages,review):
    expected=list(figures(doc,roles))
    require(set(review)=={k for k,_,_ in expected},"成图观察须覆盖逐题每幅插图")
    for key,role,plan in expected:
        try:
            obs=review[key]
            require(obs["page"] in pages and obs["page"].startswith(role+"-"),"页面或版本不符")
            fact(obs["evidence"],"图与文字对应依据")
            require(obs["evidence"]!=plan.get("use") and obs["read"]!=plan.get("expect"),
                    "需从最终页面独立反读，不能原样复制作图说明")
            compare(plan,obs["read"])
        except (ValueError,KeyError,TypeError,IndexError,ArithmeticError) as exc:
            raise ValueError(key+" 图文核对失败 "+str(exc)) from exc

