"""从学生题面生成复算表，按题比对独立作答、可见条件与实际答案。仅使用标准库。"""
import ast
import hashlib
import json
import math
import re
import limits
import physics
from pathlib import Path

# 只在单题内定位。命中是索取物理依据的触发器，不据关键词判答案。
RULES = {
    "比较量": (r"圆弧|圆心角|圆周运动",r"时间|用时",r"无关|改变|增大|变为|比较"),
    "分辨边界": (r"探测器|质谱",r"分辨|最小间距"),
    "热功": (r"气体",r"内能|放热|吸热"),
    "存量与时间": (r"喷出|喷射|水枪|喷口|流量|连续注入", r"空中|总质量|总量|任一时刻|任意时刻"),
    "接法误差": (r"内接|外接|伏安法|电流表.{0,8}接法",),
    "转接": (r"斜面|斜轨|斜坡|斜槽", r"水平|分离|离开|滑上|滑出"),
    "轨迹": (r"磁场", r"粒子|离子|质谱|比荷|电子|质子"),
    "前后沿": (r"线框|线圈|导线框", r"进入|穿入|穿出|移出|离开"),
    "回路": (r"电路图|接线|电阻箱|变压器|滑动变阻器|电压表|电流表|导轨",),
    "周期分支": (r"波形|波速|简谐横波|采样", r"时刻|周期|时间|间隔|如图"),
    "阶段": (r"碰撞|碰后|木板|滑板|共速|传送带|活塞",),
}

def require(value, message):
    if not value:
        raise ValueError(message)

def fact(s, label):
    require(isinstance(s, str) and len(s.strip()) >= 6 and
            not re.search(r"待核|待补|无法确认|需再查|TODO|未解决",s,re.I) and
            not re.fullmatch(r"(?:已经?|全部|核验|复核|验证|检查|无误|正确|通过|符合|完成|没有问题|[。，！\s])+",s),
            label+" 写明可复查的关系、数值、分支或反例")
    return s.strip()

def content(blocks):
    return "\n".join(b if isinstance(b,str) else b["caption"] if "image" in b
                     else "\n".join(" ".join(map(str,r)) for r in b["table"]) for b in blocks)

def sections(body,count,role):
    if count==1:
        return [body]
    split=re.split(r"(?m)^[ \t]*[（(](\d+)[）)]",body)
    require(split[1::2]==list(map(str,range(1,count+1))),role+" 各问须分别用（1）（2）…起段，与赋分对应")
    return split[2::2]

def tasks(body,count,role):
    """单独定位子实验的圈号问，避免用前一空的答案为后一空作证。"""
    circles="①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
    slots={}
    for i,text in enumerate(sections(body,count,role),1):
        pieces=re.split(r"(?m)^[ \t]*(["+circles+r"])",text)
        if len(pieces)<5:
            slots[str(i)]=text
        else:
            require("".join(pieces[1::2])==circles[:len(pieces)//2],role+f" 第 {i} 问子编号必须连续")
            slots.update({str(i)+k:t for k,t in zip(pieces[1::2],pieces[2::2])})
    return slots

def summaries(p,count):
    if "why" in p:
        return [p["challenge"]]
    return [" / ".join(a["challenge"] for a in p["parts"] if re.match(r"[0-9]+",a["slot"])[0]==str(i))
            for i in range(1,count+1)]

def visible(job,doc):
    """白名单导出，剔除答案、考点、隐藏数据、图形计划和评分记录。"""
    import figures
    figures.coverage(doc)
    pictures={}
    paper={"title":doc["title"],"meta":doc.get("meta",""),"questions":[]}
    template={}
    require(isinstance(doc.get("ledger"),dict) and isinstance(doc["ledger"].get("items"),list),
            '请先给出题号、分值、题型和小问数，例如 "ledger":{"items":[[1,3,"单",""],[2,8,"解",[3,5]]]}。复算后再补全六列。')
    rows=doc["ledger"]["items"]
    require(rows and len(rows)==len(doc["questions"]),"题数和记录不匹配")
    section=""
    for q,row in zip(doc["questions"],rows):
        n=str(q["id"])
        require(isinstance(row,list) and len(row)>=4,"第 "+n+" 题 blind 需编号、分值、题型、小问分值或空字符串")
        require(n==str(row[0]) and n not in template,"题号重复或错位 "+n)
        blocks=[]
        for b in q["student"]:
            if isinstance(b,str):
                blocks.append(b)
            elif "image" in b:
                f=(job/b["image"]).resolve()
                require(job in f.parents and f.suffix.lower() in {".png",".jpg",".jpeg"} and f.is_file(),
                        "第 "+n+" 题图片路径无效")
                blocks.append({"image":b["image"],"caption":b["caption"],
                               "sha256":hashlib.sha256(f.read_bytes()).hexdigest()})
                seen=pictures.setdefault(blocks[-1]["sha256"],n)
                require(seen==n or (b.get("shared") and len(str(b["shared"]))>=10),
                        f"第 {n} 题与第 {seen} 题图片相同。请为本题单独绘图，共用实验材料须明确用途")
            else:
                blocks.append({"table":b["table"]})
        section=q.get("section") or section
        item={"id":n,"section":section,"marks":row[1],"student":blocks}
        paper["questions"].append(item)
        plans=[(b.get("width",8),b.get("figure"),b.get("drawing")) for b in q["student"]
               if isinstance(b,dict) and "image" in b]
        key=json.dumps([paper["title"],paper["meta"],item,plans],sort_keys=True,ensure_ascii=False).encode()
        text=re.sub(r"\s+","",content(blocks))
        risks={k:["",""] for k,patterns in RULES.items() if all(re.search(p,text) for p in patterns)}
        p={"version":hashlib.sha256(key).hexdigest()[:24],"risks":risks,
           "images":{b["caption"]:"" for b in blocks if isinstance(b,dict) and "image" in b},
           "limits":limits.required(text)}
        focus=re.split(r"(?:^|\s)A[．.、]",content(blocks))[0] if row[2]!="解" else content(blocks)
        focus="\n".join((paper["meta"],section,focus))
        cases=physics.topics(focus)
        if cases:
            p["cases"]={k:["","",""] for k in cases}
            p["units"]=[]
        if row[2]=="解":
            slots=tasks(content(blocks),len(row[3]),"第 "+n+" 题学生版")
            p["parts"]=[{"slot":k,"given":"","challenge":"","answer":"","calc":[]} for k in slots]
            if cases:
                for part in p["parts"]:
                    part["edges"]=[]
        else:
            p.update(given="",challenge="",ask="",truth="",why=[""]*4)
        template[n]=p
    return paper,template

def blind(job,doc):
    paper,tpl=visible(job,doc)
    path=job/"proof.json"
    prior=json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    reset=[]
    for n,p in tpl.items():
        old=prior.get(n,{})
        if (old.get("version")==p["version"] and p.keys()<=old.keys() and
                set(old.get("cases",{}))==set(p.get("cases",{})) and
                set(old["risks"])==set(p["risks"]) and set(old["limits"])==set(p["limits"]) and
                [a.get("slot") for a in old.get("parts",[])]==[a["slot"] for a in p.get("parts",[])]):
            tpl[n]=old
        else:
            reset.append(n)
    if path.exists() and prior!=tpl:
        archive=job/("proof-"+hashlib.sha256(path.read_bytes()).hexdigest()[:12]+".json")
        if not archive.exists():
            archive.write_bytes(path.read_bytes())
    for name,obj in (("blind.json",paper),("proof.json",tpl)):
        (job/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding="utf-8")
    print("先独立阅读 blind.json 与原图，填写 proof.json。新建或变化题号",", ".join(reset) or "无")

def compute(expr):
    """有限实数四则运算。禁止名字查找、代码执行和无限制的幂运算。"""
    require(isinstance(expr,str) and 0<len(expr)<=240,"复算式须为不超过 240 字符的算式")
    try:
        tree=ast.parse(expr.strip(),mode="eval")
    except (SyntaxError,RecursionError) as exc:
        raise ValueError("复算式格式错误 "+expr) from exc
    def calc(node):
        if isinstance(node,ast.Constant) and type(node.value) in (int,float):
            x=float(node.value)
        elif isinstance(node,ast.Name) and node.id=="pi":
            x=math.pi
        elif isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
            x=calc(node.operand)*(-1 if isinstance(node.op,ast.USub) else 1)
        elif isinstance(node,ast.BinOp):
            a,b=calc(node.left),calc(node.right)
            if isinstance(node.op,ast.Add): x=a+b
            elif isinstance(node.op,ast.Sub): x=a-b
            elif isinstance(node.op,ast.Mult): x=a*b
            elif isinstance(node.op,ast.Div): x=a/b
            elif isinstance(node.op,ast.Pow) and abs(b)<=100: x=math.pow(a,b)
            else: raise ValueError("复算式只支持 + - * / **，指数绝对值不超过 100")
        elif (isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and len(node.args)==1
              and not node.keywords and node.func.id in ("sqrt","abs","sin","cos","tan")):
            x=(abs if node.func.id=="abs" else getattr(math,node.func.id))(calc(node.args[0]))
        else:
            raise ValueError("复算式仅可用实数、四则、幂、pi、sqrt、abs 和弧度三角函数")
        require(math.isfinite(x),"复算值非有限实数")
        return x
    require(any(isinstance(v,(ast.BinOp,ast.Call)) for v in ast.walk(tree)),"请从独立关系复算，不能只重录结果")
    return calc(tree.body)

def cite(quote,text,label):
    require(isinstance(quote,str) and len(quote.strip())>=2 and quote.strip() in text,
            label+" 在实际题文中找不到引文 "+str(quote)[:70])
    q=quote.strip()
    a=r"(?<![\d.\-−])" if q[0].isdigit() else ""
    b=r"(?![\d]|\.\d)" if q[-1].isdigit() else ""
    require(re.search(a+re.escape(q)+b,text),label+" 数字引文截断了符号或位数")

def numbers(tests,answer,label):
    require(isinstance(tests,list),label+" calc 应为数组")
    for t in tests:
        require(isinstance(t,list) and len(t)==3,label+" 用 [带单位的结果原文,复算式,绝对容差]")
        token,expr,tol=t
        require(isinstance(token,str) and token and re.search(r"(?<![\d.\-−])"+re.escape(token)+r"(?!\d|\.\d)",answer),
                label+" 复算数值未对应本问的答案原文 "+str(token))
        match=re.match(r"([+−-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)",token)
        require(match,label+" 数值引文以有符号十进制数开始")
        num=match[1].replace("−","-")
        target=float(num)
        require(math.isfinite(target) and type(tol) in (int,float) and math.isfinite(tol) and tol>=0,
                label+" 标示值或公差非法")
        mant,_,power=num.lower().partition("e")
        limit=0.5*10.0**(int(power or 0)-len(mant.partition(".")[2]))
        require(tol<=limit,label+" 容差超过末位半个单位，实测区间改验上下限")
        try:
            value=compute(expr)
        except (ValueError,ArithmeticError) as exc:
            raise ValueError(label+" 复算式错误 "+str(exc)) from exc
        require(abs(value-target)<=tol+8*max(math.ulp(value),math.ulp(target)),
                label+f" 解析标示 {token}，复算 {value:.12g}，容差 {tol:g}")

def condition_tests(question,choice=False):
    """在具体任务中检查决定性条件。正文等价表述和有意设问可用有据的反例说明。"""
    # 禁用干扰项为题干补条件。只在题内做判断，避免不同题之间串联。
    stem=re.split(r"(?:^|\s)A[．.、]",question)[0] if choice else question
    s=re.sub(r"\s+","",stem)
    gaps=physics.gaps(stem)
    whole=re.sub(r"\s+","",question)
    if (re.search("线框|线圈",s) and "磁场" in s and re.search("入场|进入|穿入|穿出|移出",s)
            and re.search("安培力|电流|功率|焦耳热|做功|电动势|时间",whole)):
        if not re.search("法向|法线|垂直(?:于)?(?:匀强)?(?:磁场|场区)?(?:的)?(?:左|右)?边界|(?:速度|运动方向).{0,12}与.{0,6}边界.{0,9}(?:成|夹角|垂直)|边界.{0,6}夹角",s):
            gaps["入场方向"]="框边平行不决定法向速度。交代速度与边界的夹角、法向分量或明确要求判断不变量"
    if ("磁场" in s and re.search("弦长|圆弧|圆周运动",s) and re.search("时间|用时",whole)
            and re.search("无关|改变|增大|变为|比较",whole) and not
            re.search("(?:保持|固定|相同|给定).{0,12}(?:距离|弦长|圆心角|偏转角)|(?:距离|弦长|圆心角|偏转角).{0,9}(?:不变|相同|一定)|首次.{0,9}(?:距|到达)|偏转半周|转过.{0,4}(?:度|°)",s)):
        gaps["比较基准"]="改变入射速率时固定弦长、固定圆心角与固定空间点不同，明确比较对象与首次到达条件"
    if "同步卫星" in s and re.search("(?:小于|大于|短于|少于)24(?:h|小时)",whole) and not re.search("恒星日|自转周期.{0,8}取|近似取24",s):
        gaps["周期精度"]="恒星日略短于 24 h，不能用近似值作严格不等式边界"
    if re.search("竖直向上喷|向上喷出",s) and "空中" in s and "质量" in s:
        if not re.search("稳定|稳态|足够长|喷射时间|开始.{0,10}(?:秒|时刻|时间|后)",s):
            gaps["时段"]="缺观测时刻或稳态条件，请检查启动阶段"
        if not re.search("上升|上行|向上运动|返回|回落|落回|落地|落到|接住|接收|落下|移走|移除|收集",s):
            gaps["范围"]="空中存量是否包含回落段，水何时退出统计范围"
    if re.search("内接|外接",s) and re.search("误差|准确|精确|选用|采用",s):
        if not (re.search("电流表.{0,15}内阻|R[_{$]*[aA]",s) and re.search("电压表.{0,15}内阻|R[_{$]*[vV]",s)
                or re.search("分流.{0,14}分压|分压.{0,14}分流",s)):
            gaps["仪表"]="选择内外接法缺比较依据，核对电流表、电压表内阻和待测量范围"
    if re.search("斜面|斜轨|斜槽",s) and re.search("底端|末端|底部|滑下|滑离",s) and re.search("水平面|水平轨道|水平段",s):
        if not re.search("相切|圆弧|圆滑|平滑|光滑连接|竖直.{0,6}(?:消失|为零)|冲量|反弹|折角|转向|过渡|碰地|着地|落地|抛出",s):
            gaps["交界"]="需说明速度转向、约束归属及能量损失，直斜面光滑不决定转接规律"
    if re.search("比荷|质荷比|荷质比",s) and "磁场" in s and re.search("间的距离|两点距离|弦长|落点",s):
        if not re.search("偏转.{0,8}(?:周|°|度|角)|半圆|直径|半径|同一边界|原边界|转过|返回|回到|圆心角",s):
            gaps["偏角"]="弦长不能直接作直径，核对轨迹和边界条件"
    return gaps

def check(job,doc):
    paper,blank=visible(job,doc)
    path=job/"proof.json"
    require(path.is_file(),"先运行 publish.py blind 并由模型独立完成 proof.json")
    proof=json.loads(path.read_text(encoding="utf-8-sig"))
    require(set(proof)==set(blank),"复算题号已变化，重新执行 blind")
    errors=[]
    for q,shown,row in zip(doc["questions"],paper["questions"],doc["ledger"]["items"]):
        n=str(q["id"])
        label="第 "+n+" 题"
        p=proof[n]
        try:
            require(p["version"]==blank[n]["version"],"学生题文、图或分值已变，重跑 blind 并重解")
            s=content(shown["student"])
            t=content(q["teacher"])
            given="\n".join([paper["meta"],shown["section"],s])
            require(set(p["images"])==set(blank[n]["images"]),"独立读图未覆盖每幅图")
            for cap,note in p["images"].items():
                fact(note,cap+" 从学生图独立读出关键量并说明用法")
            p["_limits"]=limits.validate(blank[n]["limits"],p["limits"],t)
            focus=re.split(r"(?:^|\s)A[．.、]",s)[0] if row[2]!="解" else s
            focus="\n".join([paper["meta"],shown["section"],focus])
            gaps=condition_tests(given,row[2]!="解")
            require(set(p.get("exceptions",{}))==set(gaps),
                    "。".join(k+"："+v for k,v in gaps.items())+"。先修订题面。等价条件或有意考不确定性见 proof.md")
            for k,(quote,reason) in p.get("exceptions",{}).items():
                cite(quote,focus,k)
                fact(reason,k)
                require(len(reason)>=16 and reason!=quote,k+" 说明具体等价关系，或列出两组不同预测")
            p["_limits"].extend(physics.validate(p,focus,t,cite,fact))
            require(set(p["risks"])==set(blank[n]["risks"]),"风险项缺失或多余，按 blind 模板填写")
            for k,pair in p["risks"].items():
                require(isinstance(pair,list) and len(pair)==2,k+" 缺可见条件及反证")
                cite(pair[0],focus,k)
                fact(pair[1],k)
            if row[2]!="解":
                cite(p["given"],"\n".join([paper["meta"],shown["section"],re.split(r"(?:^|\s)A[．.、]",s)[0]]),"依据")
                fact(p["challenge"],"反例检验")
                opts=re.findall(r"(?:^|\s)([ABCD])[．.、]",s)
                require(opts==list("ABCD"),"学生版选项须按 A．至 D．各列一次，行首或前加空格")
                require(p["ask"] in ("对","错") and re.fullmatch("[01]{4}",p["truth"]),"需明确选对/选错及四项真假")
                stem=re.split(r"(?:^|\s)A[．.、]",s)[0]
                neg=bool(re.search(r"(?:不正确|错误|不符合题意|不成立)的(?:选项|说法|判断)?(?:是|有)",stem))
                require(not neg or p["ask"]=="错","题干含否定设问，核对选错方向，消除双重否定")
                require(isinstance(p["why"],list) and len(p["why"])==4 and len({fact(x,"逐项依据") for x in p["why"]})==4,"四个选项各给不同依据")
                chosen="".join(a for a,b in zip("ABCD",p["truth"]) if b==("1" if p["ask"]=="对" else "0"))
                require(chosen and chosen=="".join(sorted(row[3])),"按四项真假应选 "+(chosen or "空集")+"，与记录冲突")
                if re.search(r"\d+(?:\.\d+)?\s*(?:N|m/s|J|V|Ω|W|A|kg|Hz|Pa|Wb|nm)(?![a-zA-Z])",t) and not p.get("calc"):
                    fact(p.get("symbolic",""),"含数值选择题须对解析结果补 calc，纯符号或无需运算的题说明原因")
                if "calc" in p:
                    numbers(p["calc"],t,"选择题")
            else:
                ids=[a["slot"] for a in blank[n]["parts"]]
                require([a.get("slot") for a in p["parts"]]==ids,"复算未覆盖每问，保留 slot 顺序并按 blind 模板填写")
                groups=tasks(t,len(row[3]),"教师版")
                require(list(groups)==ids,"两版子问不对应。①②等题号要在两版逐段起行")
                for part in p["parts"]:
                    i=part["slot"]
                    body=groups[i]
                    tag=f"第 {i} 问"
                    cite(part["given"],given,tag+"条件")
                    fact(part["challenge"],tag+"独立检验")
                    ans=part["answer"]
                    cite(ans,body,tag+"结论")
                    tests=part["calc"]
                    if re.search(r"\d",ans) and not tests:
                        require(not re.search(r"\d+(?:\.\d+)?\s*(?:[NJVΩWA℃]|kg|cm|m/s|mm|Hz|Pa|Wb|nm)(?![a-zA-Z])",ans),
                                tag+" 结果含带单位数值，请给出实际复算式")
                        fact(part.get("symbolic",""),tag+"含数字，补复算式或说明符号、区间的独立验证")
                    numbers(tests,ans,tag)
                    physics.coverage(ans,tests)
                    if p.get("cases") or part.get("edges"):
                        physics.edges(ans,part.get("edges",[]),fact)
                        for quote,bits,why in part.get("edges",[]):
                            p["_limits"].append(tag+"｜"+quote+" 左量低于、等于、高于右量："+bits+"。"+why)
        except (ValueError,KeyError,TypeError,IndexError,ArithmeticError) as exc:
            errors.append(label+"　"+str(exc))
    require(not errors,"独立复算未通过\n"+"\n".join(errors))
    return proof

