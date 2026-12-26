"""从同一份题稿构造原生 Word 段落、表格、公式及独立题图。"""
import re
from pathlib import Path
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT


def node(tag, *children, **attrs):
    n = OxmlElement(tag)
    for key, val in attrs.items():
        n.set(qn(tag.split(":")[0]+":"+key), str(val))
    for c in children:
        n.append(c)
    return n


class Math:
    """小型 OMML 编写器。拒绝未支持的指令，防止把源代码直接印进试题。"""
    def __init__(self, source):
        self.s = source
        self.i = 0

    def part(self):
        if self.s[self.i:self.i+1] != "{":
            raise ValueError("公式参数需要花括号 "+self.s)
        self.i += 1
        out = self.parse()
        if not out or self.s[self.i:self.i+1] != "}":
            raise ValueError("公式括号不成对或内含空项 "+self.s)
        self.i += 1
        return out

    def parse(self):
        out = []
        while self.i < len(self.s) and self.s[self.i] != "}":
            if self.s.startswith(r"\frac", self.i):
                self.i += 5
                atom = node("m:f", node("m:num", *self.part()), node("m:den", *self.part()))
            elif self.s.startswith(r"\sqrt", self.i):
                self.i += 5
                atom = node("m:rad", node("m:radPr",node("m:degHide",val=1)),node("m:deg"),node("m:e",*self.part()))
            elif self.s[self.i] == "{":
                atom = node("m:box",node("m:e",*self.part()))
            else:
                c = self.s[self.i]
                if c in "\\^_":
                    raise ValueError("不支持的公式语法，请用 Unicode 符号和带花括号的上下标 "+self.s)
                self.i += 1
                t = node("m:t")
                t.text = c
                if c.isspace():
                    t.set(qn("xml:space"),"preserve")
                atom = node("m:r",t)
            scripts = {}
            while self.i<len(self.s) and self.s[self.i] in "^_":
                op=self.s[self.i]
                if op in scripts:
                    raise ValueError("重复上下标 "+self.s)
                self.i+=1
                scripts[op]=self.part()
            if scripts:
                kind="sSubSup" if len(scripts)==2 else "sSub" if "_" in scripts else "sSup"
                atom=node("m:"+kind,node("m:e",atom))
                for op, tag in (("_","sub"),("^","sup")):
                    if op in scripts:
                        atom.append(node("m:"+tag,*scripts[op]))
            out.append(atom)
        return out

    def equation(self):
        atoms=self.parse()
        if self.i!=len(self.s) or not atoms:
            raise ValueError("无效公式 "+self.s)
        return node("m:oMath",*atoms)


def font(obj, size, bold=False, family="宋体"):
    obj.font.name="Times New Roman"
    obj.font.size=Pt(size)
    obj.font.bold=bold
    obj.font.color.rgb=RGBColor(0,0,0)
    east=obj._element.get_or_add_rPr().rFonts
    for key in ("asciiTheme","hAnsiTheme","eastAsiaTheme"):
        east.attrib.pop(qn("w:"+key),None)
    east.set(qn("w:eastAsia"),family)


def rich(p, s, size=12, bold=False):
    if s.count("$")%2:
        raise ValueError("公式界符未闭合 "+s)
    for i,value in enumerate(s.split("$")):
        if i%2:
            p._p.append(Math(value).equation())
        elif value:
            if re.search(r"\\(?:frac|sqrt|begin|end)\b|[_^]\{",value):
                raise ValueError("公式须放在两个 $ 之间 "+value)
            value=re.sub(r"(?<=\d) (?=(?:[kmnμc]?m|[kμm]?A|kg|J|W|T|N|Ω|s|C|Hz|V|Pa)(?![a-zA-Z]))",chr(160),value)
            font(p.add_run(value),size,bold,"黑体" if bold else "宋体")


def table(doc,block):
    rows=block["table"]
    n=len(rows[0])
    widths=block.get("widths",[1]*n)
    if not n or len(widths)!=n or min(widths)<=0 or any(len(row)!=n for row in rows):
        raise ValueError("表格各行列数及列宽应一致")
    tbl=doc.add_table(rows=len(rows),cols=n)
    tbl.autofit=False
    tbl.alignment=WD_TABLE_ALIGNMENT.CENTER
    border=node("w:tblBorders")
    for side in ("top","bottom","left","right","insideH","insideV"):
        border.append(node("w:"+side,val="single",sz="5",color="606973"))
    tbl._tbl.tblPr.append(border)
    for j,w in enumerate(widths):
        tbl.columns[j].width=Cm(16.4*w/sum(widths))
    for i,row in enumerate(tbl.rows):
        rp=row._tr.get_or_add_trPr()
        rp.append(node("w:cantSplit"))
        if not i:
            rp.append(node("w:tblHeader"))
        for j,c in enumerate(row.cells):
            c.width=tbl.columns[j].width
            c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p=c.paragraphs[0]
            p.alignment=Align.CENTER
            p.paragraph_format.space_before=Pt(2)
            p.paragraph_format.space_after=Pt(2)
            p.paragraph_format.keep_with_next=len(rows)<=5 and i<len(rows)-1
            if i==0:
                c._tc.get_or_add_tcPr().append(node("w:shd",fill="EEF1F4"))
            rich(p,str(rows[i][j]),11,not i)


def document(spec,blocks,role,folder,dest):
    doc=Document()
    section=doc.sections[0]
    section.page_width=Cm(21)
    section.page_height=Cm(29.7)
    section.left_margin=section.right_margin=Cm(2.1)
    section.top_margin=Cm(1.95)
    section.bottom_margin=Cm(1.95)
    section.footer_distance=Cm(1.1)
    normal=doc.styles["Normal"]
    font(normal,12)
    fmt=normal.paragraph_format
    fmt.space_after=Pt(4)
    fmt.space_before=Pt(0)
    fmt.line_spacing=1.18
    fmt.widow_control=True
    for title,sz in (("Title",18),("Heading 1",13)):
        st=doc.styles[title]
        font(st,sz,True,"黑体")
        for el in st.element.xpath("./w:pPr/w:pBdr|./w:rPr/w:spacing"):
            el.getparent().remove(el)
        st.paragraph_format.keep_with_next=True
        st.paragraph_format.space_before=Pt(6 if title!="Title" else 0)
        st.paragraph_format.space_after=Pt(6)
    doc.core_properties.title=spec["title"]+" "+role
    doc.core_properties.author="物理教研"
    doc.core_properties.comments=""
    foot=section.footer.paragraphs[0]
    foot.alignment=Align.CENTER
    rich(foot,role+"　　第 ",10)
    for field,suffix in (("PAGE"," 页　共 "),("NUMPAGES"," 页")):
        foot._p.append(node("w:fldSimple",instr=field))
        rich(foot,suffix,10)
    p=doc.add_paragraph(style="Title")
    p.alignment=Align.CENTER
    rich(p,spec["title"],18,True)
    p=doc.add_paragraph()
    p.alignment=Align.CENTER
    p.paragraph_format.keep_with_next=True
    rich(p,role+("　　"+spec["meta"] if spec.get("meta") else ""),11)
    for i,b in enumerate(blocks):
        if "table" in b:
            table(doc,b)
            continue
        if "image" in b:
            p=doc.add_paragraph()
            p.alignment=Align.CENTER
            p.paragraph_format.keep_with_next=True
            width=float(b.get("width",8))
            if not 0<width<=16.6:
                raise ValueError("题图宽度应在 0 到 16.6 cm 范围")
            p.add_run().add_picture(str(folder/b["image"]),width=Cm(width))
            p=doc.add_paragraph()
            p.alignment=Align.CENTER
            p.paragraph_format.keep_with_next=bool(b.get("keep"))
            rich(p,b["caption"],10)
            continue
        heading=b.get("heading",False)
        p=doc.add_paragraph(style="Heading 1" if heading else "Normal")
        if b.get("newpage"):
            p.paragraph_format.page_break_before=True
        if b.get("first"):
            p.paragraph_format.space_before=Pt(5)
            font(p.add_run(b["prefix"]),12,True,"黑体")
        if not heading:
            if i and "table" in blocks[i-1]:
                p.paragraph_format.space_before=Pt(4)
            p.paragraph_format.keep_together=len(b["text"])<=210
            nxt=blocks[i+1] if i+1<len(blocks) else {}
            if "image" in nxt or "table" in nxt or b.get("keep"):
                p.paragraph_format.keep_with_next=True
        rich(p,b["text"],13 if heading else 12,heading)
    doc.save(dest)

