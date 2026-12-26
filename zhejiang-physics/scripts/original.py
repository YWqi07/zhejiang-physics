"""题面与命题结构对照。只比较本卷、指定的本地对照稿及已知易重复结构。"""
import difflib
import re
import unicodedata
from solve import content, require, fact

def compact(text):
    text=unicodedata.normalize("NFKC",text)
    return "".join(re.findall(r"[\u3400-\u9fff]",text))

def skeleton(q):
    # 图号和选项次序不应主导题干匹配。保留中文概念词，略去数值、符号和单位。
    stem="\n".join(x for x in q["student"] if isinstance(x,str))
    stem=re.split(r"(?:^|\s)A[．.、]",stem)[0]
    return compact(re.sub(r"如图[甲乙丙丁]?|图\s*\d+|第\s*\d+\s*题","",stem))

def recurring(text):
    s=re.sub(r"\s+","",text)
    profiles=[
        (("正碰|一维碰撞","静止","碰后|反弹","向左|相反|反向|反弹"),"静止靶球、入射球反弹后求速度或损失"),
        (("正方形|方形","线框","进入|入场","电荷量|安培力"),"方框匀速完全入场后比较电量和力"),
        (("离子","加速电压|电压加速","质谱|半圆|半周","分辨|间距"),"半圆质谱、落点间隔和探测范围"),
        (("导体棒","导轨","热量|焦耳热","电荷量|电量"),"导轨运动中串问电荷和焦耳热")]
    return [note for rules,note in profiles if all(re.search(r,s) for r in rules)]

def signature(q):
    d=q.get("design",{})
    values=[]
    for k in ("evidence","turn","task"):
        val=fact(d.get(k),f"第 {q['id']} 题 design.{k}")
        values.append(compact(val))
    require(all(values) and len(set(values))==3,"需分别概括可用信息、关键判断、设问任务")
    return values

def review(doc,previous=None):
    records=[]
    flags=[]
    if previous is not None:
        for q in previous["questions"]:
            records.append(("上卷 "+str(q["id"]),skeleton(q),signature(q) if "design" in q else None))
    for q in doc["questions"]:
        tag="第 "+str(q["id"])+" 题"
        sig=signature(q)
        d=q["design"]
        adapted=d.get("adapted",False)
        if adapted:
            require(any("变式" in t or "改编" in t for t in doc["requirements"]),
                    tag+" 仅在用户要求变式或改编时使用 adapted")
            require("变式" in content(q["teacher"]) or "改编" in content(q["teacher"]),tag+" 教师版须标出改编或变式")
        stem=skeleton(q)
        hits=recurring(content(q["student"]))
        for where,old,prior in records:
            same=sum(a==b for a,b in zip(sig,prior)) if prior else 0
            if same==3 or (len(stem)>=20 and old==stem):
                require(adapted,tag+" 与"+where+" 的结构或去数值题干一致。改变取证、转折或任务后重命题")
            ratio=difflib.SequenceMatcher(None,stem,old,autojunk=False).ratio()
            if same>=2 or (min(len(stem),len(old))>=18 and ratio>=0.72):
                hits.append(where+" 的取证路径或文字相近")
        if hits:
            change=fact(d.get("difference"),tag+" 命中 "+"/".join(hits)+"，需说明旧解在哪一步失效")
            require(len(change)>=14 and not re.fullmatch(r".{0,4}(?:已原创|已修改|更换了?数值|换背景|原题改编).{0,5}",change),
                    tag+" 写清新增的可见证据和由此改变的判断")
            flags.append(tag+" 对照 "+"/".join(hits)+"。复核是否仍可照搬旧解。"+change)
        records.append(("本卷 "+str(q["id"]),stem,sig))
    return flags

