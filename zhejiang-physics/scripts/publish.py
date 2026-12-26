"""物理试卷双格式交付。用法见 references/delivery.md。"""
import argparse
import datetime
import hashlib
import html
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from xml.etree import ElementTree as XML

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import audit
import figures
import solve
import diagrams
import original

ROLES={"student":"学生卷","teacher":"教师解析"}
RECEIPT="验收单.html"
WS="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MS="{http://schemas.openxmlformats.org/officeDocument/2006/math}"


def ensure(ok,why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")


def run(args,timeout=150):
    proc=subprocess.run(list(map(str,args)),text=True,capture_output=True,encoding="utf-8",
                        errors="replace",timeout=timeout,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    ensure(proc.returncode==0,(proc.stderr or proc.stdout)[-1200:] or "工具返回错误")
    return proc.stdout.strip().lstrip("\ufeff")


def prepare_runtime(modules=("docx","pypdf","PIL")):
    # 普通 Windows Python 不一定有排版库。只尝试已安装的运行环境，不改系统配置。
    paths=[]
    if os.name=="nt":
        exe=Path(sys.executable)
        if exe.parent.parent.name=="dependencies":
            paths.append(exe.parent.parent)
        if not paths or not (paths[0]/"native/poppler/Library/bin/pdftoppm.exe").exists():
            try:
                found=run(["powershell.exe","-NoProfile","-NonInteractive","-Command",
                           "(Get-AppxPackage '*CodexPrimaryRuntime*').InstallLocation"],25)
                paths.extend(Path(x)/"dependencies" for x in found.splitlines() if x.strip())
            except (ValueError,OSError,subprocess.TimeoutExpired):
                pass
        for root in reversed(paths):
            for d in [root/"native/powershell",root/"native/poppler/Library/bin"]:
                if d.is_dir():
                    os.environ["PATH"]=str(d)+os.pathsep+os.environ.get("PATH","")
    if not all(importlib.util.find_spec(x) for x in modules):
        if not os.environ.get("ZJPHYSICS_RETRY"):
            for rt in paths:
                exe=rt/"python/python.exe"
                if exe.is_file() and exe.resolve()!=Path(sys.executable).resolve():
                    env=dict(os.environ,ZJPHYSICS_RETRY="1")
                    sys.exit(subprocess.call([str(exe),"-B","-X","utf8",str(Path(__file__).resolve()),*sys.argv[1:]],env=env))
        raise ValueError("当前 Python 缺少 "+", ".join(x for x in modules if not importlib.util.find_spec(x))+"。由模型补齐依赖，PIL 对应 Pillow")


def source(job):
    path=job/"paper.json"
    doc=audit.read(path)
    ensure(isinstance(doc.get("title"),str) and doc["title"].strip(),"缺少试卷名称")
    ensure(isinstance(doc.get("requirements"),list) and doc["requirements"] and all(isinstance(x,str) and x.strip() for x in doc["requirements"]),"缺少本次命题要求")
    versions=doc.get("versions",list(ROLES))
    ensure(versions and len(set(versions))==len(versions) and set(versions)<=ROLES.keys(),"版本设置错误")
    ledger=doc["ledger"]
    questions=doc["questions"]
    doc["_coverage"]=figures.coverage(doc)
    ensure(len(questions)==len(ledger["items"]),"题稿和核验记录题数不同")
    out={k:[] for k in ROLES}
    attachments=[path]
    texts={}
    for key in ROLES:
        lines=[]
        for q,row in zip(questions,ledger["items"]):
            number,points=row[:2]
            ensure(str(number)==str(q["id"]),"题号与核验记录不一致")
            ensure(str(number).isdecimal(),"主编号用数字，子题放在同一题内")
            if q.get("section"):
                if key=="student":
                    lines.append(q["section"])
                out[key].append({"heading":True,"text":q["section"],"newpage":key in q.get("break",[])})
            blocks=q[key]
            ensure(isinstance(blocks,list) and blocks and isinstance(blocks[0],str) and blocks[0].strip(),"每题以题文或答案开头")
            prefix=f"{number}．"+(f"（{points:g}分）" if points is not None else "")
            for pos,b in enumerate(blocks):
                if isinstance(b,str):
                    block={"text":b,"keep":(pos==0 and len(blocks)>1) or
                           (key=="student" and row[2]!="解" and pos<len(blocks)-1)}
                    if pos==0:
                        block.update(first=True,prefix=prefix,newpage=not q.get("section") and key in q.get("break",[]))
                    lines.append(block.get("prefix","")+b)
                elif isinstance(b,dict) and "table" in b:
                    block=b
                    lines.extend(" ".join(map(str,y)) for y in b["table"])
                else:
                    ensure(isinstance(b,dict) and b.get("image") and b.get("caption"),"图需相对路径和图题")
                    picture=(job/b["image"]).resolve()
                    ensure(job in picture.parents and picture.is_file() and picture.suffix.lower() in (".jpg",".jpeg",".png"),"只接收当前任务内的 PNG 或 JPEG 题图")
                    attachments.append(picture)
                    block=dict(b,keep=key=="student" and row[2]!="解" and pos<len(blocks)-1)
                    lines.append(b["caption"])
                out[key].append(block)
        texts[key]="\n".join(lines)
    if doc.get("compare"):
        other=job/"previous.json"
        attachments.append(other)
        old=audit.read(other)
        ensure(not audit.audit(old)[0],"前次对照记录有误")
    else:
        old=None
    proof=solve.check(job,doc)
    doc["_proof"]=proof
    attachments.append(job/"proof.json")
    if "verify" not in ledger:
        ledger["verify"]={str(row[0]):solve.summaries(proof[str(row[0])],len(row[3])) for row in ledger["items"]}
    figures.template(doc,set(versions)|{"student"})
    err,warn=audit.finish(ledger,texts["student"],texts["teacher"],old)
    comparison=job/"previous-paper.json"
    prior=None
    if comparison.is_file():
        ensure(job in comparison.resolve().parents,"前卷对照稿限当前任务内文件")
        attachments.append(comparison)
        prior=audit.read(comparison)
    warn.extend(original.review(doc,prior))
    warn.extend("第 "+n+" 题 "+entry for n,p in proof.items() for entry in p["_limits"] if entry.startswith("适用性复判"))
    doc["_comparison"]=prior is not None
    ensure(not err,"题稿未通过，先处理\n"+"\n".join(err))
    for title in (doc["title"],doc.get("meta",""),texts["student"],*[q.get("section","") for q in questions]):
        ensure(not re.search(r"参考答案|评分细则|教师解析|答案[：:]|【解析】|EditProbe|待补图|TODO",title),"学生内容存在泄答或未完成标记")
    # 把核验依据和渲染工具版本绑定到本次题稿。另存试卷不会修改原任务。
    stamps={p.relative_to(job).as_posix():digest(p) for p in attachments}
    stamps.update({"script/"+n:digest(HERE/n) for n in ("publish.py","paperdoc.py","audit.py","solve.py","physics.py","figures.py","limits.py","original.py","diagrams.py","word_export.ps1")})
    return doc,out,versions,warn,stamps


def export(root,paths):
    if os.name=="nt":
        shell=shutil.which("pwsh") or shutil.which("powershell.exe")
        if shell:
            try:
                result=run([shell,"-NoProfile","-NonInteractive","-File",HERE/"word_export.ps1","-Folder",root])
                return json.loads(result.splitlines()[-1])
            except (ValueError,subprocess.TimeoutExpired) as exc:
                print("Word 导出不可用。",exc)
    soffice=os.environ.get("ZJ_SOFFICE") or shutil.which("soffice") or shutil.which("libreoffice")
    ensure(soffice,"没有可用的 Word 或 LibreOffice 导出引擎，不能签发双格式验收单")
    run([soffice,"-env:UserInstallation="+(root/"profile").as_uri(),"--headless","--convert-to","pdf","--outdir",root,*paths])
    return {"engine":"LibreOffice","results":[]}


def norm(t):
    return "".join(c for c in unicodedata.normalize("NFKC",t) if c.isalnum())


def inspect(docx,blocks,stats,job):
    from pypdf import PdfReader
    from docx import Document
    with zipfile.ZipFile(docx) as z:
        ensure(not z.testzip(),"DOCX 内容损坏")
        settings=XML.fromstring(z.read("word/settings.xml"))
        ensure(settings.find(WS+"documentProtection") is None and settings.find(WS+"writeProtection") is None,"Word 存在编辑限制")
        body=XML.fromstring(z.read("word/document.xml"))
        paragraphs=body.findall(".//"+WS+"p")
        texts=["".join(n.text or "" for n in p.iter(WS+"t")) for p in paragraphs]
        merged=norm("".join(texts))
        nt=len(body.findall(".//"+WS+"tbl"))
        ne=len(body.findall(".//"+MS+"oMath"))
        ni=len(body.findall(".//"+WS+"drawing"))
        expected=[]
        for b in blocks:
            if "image" in b:
                expected.append(b["caption"])
            elif "table" in b:
                expected.extend(str(v) for row in b["table"] for v in row)
            else:
                expected.append(b.get("prefix","")+b["text"])
        ensure(nt==sum("table" in x for x in blocks) and ni==sum("image" in x for x in blocks),"图表数量不一致")
        rels={r.get("Id"):r.get("Target") for r in XML.fromstring(z.read("word/_rels/document.xml.rels"))}
        actual=[]
        for node in body.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}blip"):
            ref=node.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed")
            actual.append(hashlib.sha256(z.read("word/"+rels[ref])).hexdigest())
        ensure(actual==[digest(job/b["image"]) for b in blocks if "image" in b],"Word 内嵌图片内容或图序与题稿不符")
        ensure(ne==sum(t.count("$")//2 for t in expected),"Word 公式数量错误")
        for line in expected:
            raw=norm(re.sub(r"\$[^$]*\$","",line))
            ensure(raw in merged,"缺少可编辑文字 "+line[:36])
        ensure(len(merged)>6 and "EditProbe" not in merged,"非原生正文或存在试写残留")
    if stats:
        ensure(stats["tables"]==nt and stats["math"]==ne,"Word 未识别全部表格或公式")
    else:
        with tempfile.TemporaryDirectory() as d:
            copy=Path(d)/"probe.docx"
            probe=Document(docx)
            probe.paragraphs[0].add_run("EditProbe")
            probe.save(copy)
            ensure("EditProbe" in Document(copy).paragraphs[0].text,"DOCX 修改回读失败")
    pdf=docx.with_suffix(".pdf")
    ensure(pdf.is_file() and pdf.stat().st_size>800,"未生成对应 PDF")
    reader=PdfReader(str(pdf))
    pages=[x.extract_text() or "" for x in reader.pages]
    ensure(pages and all(len(norm(t))>=6 and "\ufffd" not in t for t in pages),"PDF 空页、缺字或文字不可读")
    if stats:
        ensure(len(pages)==stats["pages"],"Word 与 PDF 页数不同")
    txt=norm("".join(pages))
    # 校验中文短语，公式和跨页拆行的外观仍需逐页看图。
    chunks=re.findall(r"[\u3400-\u9fff]{2,12}|\d+(?:\.\d+)?", " ".join(texts))
    missing=[item for item in chunks if norm(item) not in txt]
    ensure(not missing,"PDF 未找到 Word 中的文字 "+str(missing[:6]))
    for b in blocks:
        if b.get("first"):
            ensure(norm(b["prefix"]) in txt,"PDF 主编号或题分缺失 "+b["prefix"])
    captions={}
    for b in blocks:
        if "image" in b:
            label=norm(b["caption"])
            found=[i for i,t in enumerate(pages,1) if label in norm(t)]
            ensure(label and found,"PDF 中不能定位图题 "+b["caption"])
            captions[b["caption"]]=found
    if ni:
        # 比较图题所在页与实际绘制的图像，而非只搜索图题文字。
        def count_images(stream,resources,level=0):
            from pypdf.generic import ContentStream
            if stream is None or level>6:
                return 0
            objects=resources.get("/XObject",{})
            if hasattr(objects,"get_object"):
                objects=objects.get_object()
            total=0
            for args,op in ContentStream(stream,reader).operations:
                if op==b"INLINE IMAGE":
                    total+=1
                if op!=b"Do":
                    continue
                x=objects[args[0]].get_object()
                if x.get("/Subtype")=="/Image":
                    total+=1
                elif x.get("/Subtype")=="/Form":
                    res=x["/Resources"] if "/Resources" in x else resources
                    total+=count_images(x,res,level+1)
            return total
        counts=[count_images(pg.get_contents(),pg["/Resources"]) for pg in reader.pages]
        ensure(sum(counts)>=ni,"PDF 实际绘制的题图数量不足")
        for i,num in enumerate(counts,1):
            ensure(num>=sum(found==[i] for found in captions.values()),f"第 {i} 页有图题但缺对应题图")
    return {"pages":len(pages),"tables":nt,"equations":ne,"images":ni,"chars":len(merged),"chunks":len(chunks),"captions":captions}


def render(pdf,view,role,count):
    app=shutil.which("pdftoppm")
    if app:
        run([app,"-png","-r","108",pdf,view/role])
    else:
        import fitz
        with fitz.open(pdf) as f:
            for i,p in enumerate(f,1):
                p.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).save(str(view/f"{role}-{i}.png"))
    images=sorted(view.glob(role+"-*.png"),key=lambda p:int(p.stem.rsplit("-",1)[1]))
    ensure(len(images)==count,"未能生成全部页面预览")
    return images


def preflight(job):
    doc,_,_,warnings,_=source(job)
    print("题稿与独立复算记录一致。尚未核对最终成图。题数",len(doc["questions"]))
    for w in warnings:
        print("待复判",w)


def build(job):
    doc,blocks,versions,warnings,stamp=source(job)
    prepare_runtime()
    diagrams.generate(job,doc,existing=True)
    diagrams.pixels(job,doc)
    from paperdoc import document
    with tempfile.TemporaryDirectory(dir=job) as tmp:
        root=Path(tmp)
        view=root/"view"
        view.mkdir()
        paths={}
        for role in versions:
            path=root/(ROLES[role]+".docx")
            document(doc,blocks[role],ROLES[role],job,path)
            paths[role]=path
        engine=export(root,list(paths.values()))
        proofs={s["name"]:s for s in engine["results"]}
        if engine["engine"].startswith("Microsoft"):
            ensure(set(proofs)=={p.name for p in paths.values()},"Word 试改记录不完整")
        info={"engine":engine["engine"],"stats":{},"files":{},"pages":{},"warnings":warnings,"sources":stamp,
              "date":datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
        for role,path in paths.items():
            stats=inspect(path,blocks[role],proofs.get(path.name),job)
            info["stats"][role]=stats
            pdf=path.with_suffix(".pdf")
            for p in [path,pdf]:
                info["files"][p.name]=digest(p)
                shutil.copyfile(p,view/p.name)
            for pic in render(pdf,view,role,stats["pages"]):
                info["pages"][pic.name]=digest(pic)
        target=job/("preview-"+digest(job/"paper.json")[:8]+"-"+root.name)
        save(view/"manifest.json",info)
        review={"edition":digest(view/"manifest.json"),"pages":dict.fromkeys(info["pages"],""),
                "requirements":["" for _ in doc["requirements"]],"alerts":["" for _ in warnings],
                "figures":figures.template(doc,versions),"physics":"","originality":"","student":""}
        save(view/"review.json",review)
        view.rename(target)
    print("尚待模型逐页查看。填写此目录的 review.json 并执行 accept")
    print(target)
    print(json.dumps(info["stats"],ensure_ascii=False))
    for i,s in enumerate(warnings,1):
        print(i,s)


def evidence(view):
    job=view.parent
    doc,_,roles,warnings,stamp=source(job)
    info=audit.read(view/"manifest.json")
    review=audit.read(view/"review.json")
    ensure(stamp==info["sources"] and warnings==info["warnings"],"题稿、图片或核验规则发生变化，需重新生成")
    ensure(review["edition"]==digest(view/"manifest.json"),"观察记录不属于本次成品")
    expected={ROLES[k]+ext for k in roles for ext in (".docx",".pdf")}
    ensure(set(info["files"])==expected and set(info["stats"])==set(roles),"缺少要求的双格式成品")
    for n,val in {**info["files"],**info["pages"]}.items():
        ensure(Path(n).name==n and digest(view/n)==val,"待交文件已变更 "+n)
    ensure(set(review["pages"])==set(info["pages"]) and len(info["pages"])==sum(v["pages"] for v in info["stats"].values()),"逐页观察未覆盖成品")
    ensure(len(review["requirements"])==len(doc["requirements"]) and len(review["alerts"])==len(warnings),"要求或提示未逐项核对")
    for s in [*review["pages"].values(),*review["requirements"],*review["alerts"],review["physics"],review["originality"],review["student"]]:
        ensure(isinstance(s,str) and len(s.strip())>=8 and not re.search("待核|待改|未检查|待人工|未完成|尚未|未确认|有问题|未通过|无法核实|看不到",s),"须先解决问题并给出具体检查事实，不能空签 "+str(s))
    ensure(len(set(review["pages"].values()))==len(review["pages"]),"每页观察应能定位到该页")
    figures.validate(doc,roles,info["pages"],review["figures"])
    for q in doc["questions"]:
        for role in roles:
            pics=[b for b in q[role] if isinstance(b,dict) and "image" in b]
            for i,b in enumerate(pics,1):
                k=f"{role}-{q['id']}-{i}"
                page=int(Path(review["figures"][k]["page"]).stem.split("-")[-1])
                ensure(page in info["stats"][role]["captions"][b["caption"]],k+" 观察页与实际图题不对应")
    return doc,info,review


def report(data):
    doc,info,rev=data
    esc=lambda s:html.escape(str(s))
    ledger=doc["ledger"]
    parts=ledger["items"]
    def section(title,heads,rows):
        return "<section><h2>"+esc(title)+"</h2><table><thead><tr>"+"".join("<th>"+esc(t)+"</th>" for t in heads)+"</tr></thead><tbody>"+"".join("<tr>"+"".join("<td>"+esc(cell)+"</td>" for cell in row)+"</tr>" for row in rows)+"</tbody></table></section>"
    score=f"{ledger['total']:g} 分" if ledger["total"] is not None else "未设分值"
    pagecount=sum(x["pages"] for x in info["stats"].values())
    files=info["files"]
    t=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>物理命题验收单</title><style>
body{font:15px/1.7 "Microsoft YaHei",sans-serif;color:#173346;background:#fff;margin:30px auto;max-width:960px;padding:0 16px}h1{font-size:25px;margin:5px 0}h2{font-size:18px;margin:18px 0 5px}
strong{color:#066654}small,p{color:#455863}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #d4dce1;text-align:left;padding:7px 10px;vertical-align:top;overflow-wrap:anywhere}th{background:#edf4f4}tr{break-inside:avoid}td:first-child{width:19%}h2{break-after:avoid}a{display:inline-block;color:#006b59;margin-right:17px}code{overflow-wrap:anywhere}
@media print{body{margin:0;font-size:10pt}nav{display:none}h1{font-size:16pt}h2{font-size:13pt}}
</style><strong>流程验收通过　　教师留存</strong><h1>''',esc(doc["title"]),"　验收单</h1>",
       f"<p>{len(parts)} 题　{esc(score)}　{len(files)} 份文件　已记录 {pagecount} 页观察<br>{esc(info['date'])}　{esc(info['engine'])} 导出　同一会话复核</p>",
       "<nav>"+"".join('<a download href="./'+esc(n)+'">'+esc(n)+'</a>' for n in files)+"</nav>"]
    t.append(section("命题要求与落实位置",["要求","落实情况"],zip(doc["requirements"],rev["requirements"])))
    word=info["engine"].startswith("Microsoft")
    t.append(section("成品检查",["版本","页数","原生正文和对象","导出与回读"],
             [(ROLES[k],s["pages"],f"文字、数字 {s['chars']} 字符，表格 {s['tables']} 个，公式 {s['equations']} 个，题图 {s['images']} 幅",
               ("Word 试改副本并重开，" if word else "DOCX 库试改并重开，")+f"核对 PDF 中 {s['chunks']} 段中文或数字") for k,s in info["stats"].items()]))
    checks=[("答案与分值","选项比对及各级赋分核算无冲突。" if ledger["total"] is not None else "已按无分值任务核对作答记录，不统计分值。"),
            ("物理条件",rev["physics"]),("原创和迁移",rev["originality"]),("学生题面",rev["student"])]
    t.append(section("审题结果",["项目","依据"],checks))
    coverage=doc["_coverage"]
    t.append("<p>学生题稿配图覆盖 "+str(len(coverage))+" / "+str(len(parts))+" 题，共 "+str(sum(coverage.values()))+" 幅。"+
             ("已核对学生版页面及图题。" if "student" in info["stats"] else "本次未导出学生版。")+
             ("另对照了本地前卷题稿。" if doc["_comparison"] else "自动比对范围为本卷及内置易重复结构。")+"未做全网查重。</p>")
    if "teacher" in info["stats"]:
        t.append(section("逐题图示与设计",["题号","学生从图中取得的证据","关键判断与迁移"],
            [(q["id"]," / ".join(doc["_proof"][str(q["id"])]["images"].values()),
              q["design"]["turn"]+"。"+q["design"].get("difference",q["design"]["task"])) for q in doc["questions"]]))
        limits=[(n+" 题",entry) for n,p in doc["_proof"].items() for entry in p["_limits"]]
        if limits:
            t.append(section("模型与边界回代",["题号","验证结果"],limits))
    if info["warnings"]:
        t.append(section("提示复判",["原提示","处理依据"],zip(info["warnings"],rev["alerts"])))
    if "teacher" in info["stats"]:
        rows=[]
        for num,val,key,ans,concept,model in parts:
            notes=ledger["verify"][str(num)]
            note=" / ".join(x if isinstance(x,str) else x[0] for x in notes)
            proof=doc["_proof"][str(num)]
            if key!="解":
                result="选"+proof["ask"]+"，复算 "+ans+"。"+note+"　"+"　".join(
                    k+(" 真，" if bit=="1" else " 假，")+why for k,bit,why in zip("ABCD",proof["truth"],proof["why"]))
            else:
                result="　".join(f"（{a['slot']}）{a['answer']}。{a['challenge']}" for a in proof["parts"])
            rows.append((str(num)+" 题"+(f"　{val:g} 分" if val is not None else ""),concept,result))
        t.append(section("逐题复算摘要",["题号","考查判断","核对依据"],rows))
        riskrows=[(n+" 题 · "+k,quote,why) for n,p in doc["_proof"].items() for k,(quote,why) in p["risks"].items()]
        riskrows.extend((n+" 题 · 条件复判 "+k,quote,why) for n,p in doc["_proof"].items()
                        for k,(quote,why) in p.get("exceptions",{}).items())
        if riskrows:
            t.append(section("易错条件与反例",["题号","题面依据","如何排除歧义"],riskrows))
        arithmetic=[]
        for n,p in doc["_proof"].items():
            for i,a in enumerate(p.get("parts",[p]),1):
                for token,expr,tol in a.get("calc",[]):
                    arithmetic.append((n+" 题"+(f" 第 {a['slot']} 问" if "parts" in p else ""),token,
                                      f"{expr} ≈ {solve.compute(expr):.10g}",f"{tol:g}"))
        if arithmetic:
            t.append(section("数值回算",["位置","答案原文","独立算式（同单位）","绝对容差"],arithmetic))
    if rev["figures"]:
        t.append(section("逐图核对",["版本与题号","成图反读记录"],
            [(ROLES[k.split("-")[0]]+" 第 "+k.split("-")[1]+" 题 图 "+k.split("-")[2],v["evidence"])
             for k,v in rev["figures"].items()]))
    t.append(section("逐页查看记录",["页面","观察"],[(ROLES[k.split("-")[0]]+" 第 "+str(int(Path(k).stem.split("-")[1]))+" 页",v) for k,v in rev["pages"].items()]))
    t.append(section("交付版本",["文件","SHA-256 文件校验值"],files.items()))
    t.append("<p>仅对应本次交付的文件。教师修改 Word 后应重新导出 PDF，旧验收单不适用于修改稿。程序核对文件、记录和数值，题意、图示与创新性由命题模型复核。未做学生实测。</p></html>")
    return "".join(t).encode("utf-8")


def accept(view):
    data=evidence(view)
    contents=report(data)
    dest=view.parent/"成品"
    if dest.exists():
        dest=view.parent/("成品-"+digest(view/"manifest.json")[:10])
    ensure(not dest.exists(),"该版本已生成，请用 audit 核验，不覆盖教师修改")
    with tempfile.TemporaryDirectory(dir=view.parent) as tmp:
        d=Path(tmp)/"result"
        d.mkdir()
        for n in data[1]["files"]:
            shutil.copyfile(view/n,d/n)
        (d/RECEIPT).write_bytes(contents)
        d.rename(dest)
    save(view/"published.json",{"path":dest.name,"report":hashlib.sha256(contents).hexdigest(),"review":digest(view/"review.json")})
    check(view)


def check(view):
    data=evidence(view)
    log=audit.read(view/"published.json")
    ensure(Path(log["path"]).name==log["path"],"成品路径无效")
    dest=view.parent/log["path"]
    for name,fingerprint in data[1]["files"].items():
        ensure(digest(dest/name)==fingerprint,"成品缺失或已修改，旧验收单失效 "+name)
    ensure(log["review"]==digest(view/"review.json") and log["report"]==digest(dest/RECEIPT)
           and report(data)==(dest/RECEIPT).read_bytes(),"验收记录已变化，不能沿用旧结论")
    print("流程验收通过。仅适用于本次文件。")
    for n in [*data[1]["files"],RECEIPT]:
        print(dest/n)


if __name__=="__main__":
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["blind","check","build","accept","audit"])
    cli.add_argument("directory",type=Path)
    arg=cli.parse_args()
    try:
        target=arg.directory.resolve()
        ensure(target!=HERE.parent and HERE.parent not in target.parents,"任务请放在技能目录外")
        if arg.action=="blind":
            doc=audit.read(target/"paper.json")
            figures.coverage(doc)
            if any(isinstance(b,dict) and "drawing" in b for q in doc["questions"]
                   for r in ROLES for b in q.get(r,[])):
                prepare_runtime(("PIL",))
                diagrams.generate(target,doc)
            solve.blind(target,doc)
        else:
            {"check":preflight,"build":build,"accept":accept,"audit":check}[arg.action](target)
    except (ValueError,KeyError,TypeError,IndexError,ImportError,ArithmeticError,OSError,subprocess.TimeoutExpired,zipfile.BadZipFile) as e:
        print("本次未通过验收。",e)
        sys.exit(1)


