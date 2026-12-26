"""离线审查题面用语、配分、答案一致性与重复设问。另含两种物理反例检查。用法见 references/review.md。"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

# 单选数量、单选分、选择Ⅱ数量、选择Ⅱ分
FORMATS = {18: (10, 3, 3, 4), 20: (13, 3, 2, 3), 22: (13, 3, 3, 2)}


def numeric(n):
    return type(n) in (int, float) and math.isfinite(n) and n > 0


def check_parts(value, parts, label, errors):
    if not isinstance(parts, list) or not parts:
        raise ValueError(label + " 缺少评分点")
    subtotal = leaves = 0
    for i, p in enumerate(parts, 1):
        node = f"{label}（{i}）"
        mark = p[0] if isinstance(p, list) and p else p
        if not numeric(mark):
            raise ValueError(node + " 分值应为正数")
        leaves += check_parts(mark, p[1:], node, errors) if isinstance(p, list) else mark
        subtotal += mark
    if not math.isclose(subtotal, value, abs_tol=1e-8):
        errors.append(f"{label} 标称 {value:g}，明细 {subtotal:g}，差 {subtotal-value:+g}")
    return leaves


def clean(s):
    return re.sub(r"[\s、，。·,./_-]", "", s).casefold()


def audit(data, previous=None):
    unscored = isinstance(data, dict) and "total" in data and data["total"] is None and "format" not in data
    if not isinstance(data, dict) or (not unscored and not numeric(data.get("total"))):
        raise ValueError("缺少 total 正数")
    fmt = data.get("format")
    if fmt is not None and (type(fmt) is not int or fmt not in FORMATS):
        raise ValueError("标准卷用 18、20 或 22，自定结构省略 format")
    rows = data.get("items")
    if not isinstance(rows, list) or not rows:
        raise ValueError("缺少 items")
    errors, warnings, ids = [], [], set()
    if fmt and (len(rows) != fmt or data['total'] != 100):
        errors.append(f"{fmt} 题标准卷须有 {fmt} 个主编号、100 分")
    marks, actual, seen, old = 0, 0, {}, {}
    if previous is not None:
        for r in previous["items"]:
            old.setdefault(clean(r[4]), []).append((r[0], clean(r[5])))
    for pos, row in enumerate(rows, 1):
        if not isinstance(row, list) or len(row) != 6:
            raise ValueError(f"第 {pos} 行应为六列")
        ident, points, key, record, decision, context = row
        if type(ident) not in (str, int):
            raise ValueError("题号须为文字或整数")
        ident = str(ident).strip()
        name = f"第 {ident} 题"
        if not ident or ident in ids:
            errors.append(name + " 编号缺失或重复")
        ids.add(ident)
        if (points is not None if unscored else not numeric(points)) or not all(isinstance(f, str) and clean(f) for f in (key, decision, context)):
            raise ValueError(name + " 缺分数、题型、关键判断或情境")
        marks += points or 0
        if fmt:
            n1, w1, n2, w2 = FORMATS[fmt]
            expected, w = ("单", w1) if pos <= n1 else ("选", w2) if pos <= n1+n2 else ("解", None)
            if ident != str(pos) or not key.startswith(expected) or (w and points != w):
                errors.append(name + f" 编号、题型或分值与标准卷第 {pos} 位不符")
        if key == "解":
            if unscored:
                if not isinstance(record,list) or not record or any(x is not None for x in record):
                    raise ValueError(name+" 无配分时请按各小问列出 null")
            else:
                actual += check_parts(points, record, name, errors)
        elif re.fullmatch("[单选多][ABCD]+", key):
            actual += points or 0
            if not isinstance(record, str) or not re.fullmatch("[ABCD]+", record):
                errors.append(name + " 独立核验没有形成确定的选项集合")
            else:
                chosen = set(key[1:])
                if len(chosen) != len(key)-1 or len(set(record)) != len(record) or chosen != set(record):
                    errors.append(name + f" 参考答案 {key[1:]} 与复核 {record} 不一致或含重复项")
                if (key[0] == "单" and len(chosen) != 1) or (key[0] == "多" and len(chosen) < 2):
                    errors.append(name + " 正确选项数量不符")
        else:
            raise ValueError(name + " 用单A、选AC、多BC或解")
        d, c = clean(decision), clean(context)
        if d in seen:
            warnings.append(f"{name} 与本卷第 {seen[d]} 题的关键判断相同，请核对层次")
        seen[d] = ident
        for old_id, old_context in old.get(d, []):
            warnings.append(f"{name} 与上卷第 {old_id} 题" +
                            ("方法与情境均相同" if old_context == c else "关键判断相同，检查是否仅换背景"))
    if not unscored and not math.isclose(marks, data["total"], abs_tol=1e-8):
        errors.append(f"标称总分 {data['total']:g}，主编号合计 {marks:g}")
    if not math.isclose(actual, marks, abs_tol=1e-8):
        errors.append(f"主编号合计 {marks:g}，按最小独立评分点合计 {actual:g}")
    return errors, warnings


def scan(student, teacher=""):
    """只提示可能漏审的语言线索。命题模型须自行结合上下文判断。"""
    def compact(t):
        return re.sub(r"\s+", "", t).replace("圖","图").replace("＝","=").replace("−","-")
    s, t = compact(student), compact(teacher)
    if not s:
        raise ValueError("题面为空，所需输入是 UTF-8 纯文本")
    rules = [
        (s, r"(?:恰|刚)(?:好|能|好能|可)?(?:发生|产生|引起)光电效应",
         "光电阈值处初动能和遏止电压为零，逐项代入，复查倍数与降频。"),
        (s, r"(?:简谐[横纵]?波|波形|波速).{0,115}(?:采样|相邻测点|位移.{0,6}表|等间[隔距])",
         "等距记录可能漏掉整周，构造第二个波长并检查额外限制。"),
        (s, r"(?:线框|线圈).{0,85}(?:穿过|进入).{0,105}(?:离开|穿出).{0,45}(?:电量|电荷量)",
         "进出两段电流方向可能相反，核对净电荷与绝对值累计。"),
        (s, r"(?:临界角|全反射|折射率).{0,55}(?:照亮|照到|亮斑)",
         "辨明光到达界面和光从界面透出的范围。"),
        (s, r"(?:导体棒|金属棒|导轨).{0,390}(?:下滑|滑行|通过|运动|位移).{0,20}\d(?:\.\d+)?m(?:时|后|处|，).{0,18}(?:速率|速度)",
         "从动力学独立核验速度与位移，不可只校验能量守恒。"),
        (s, r"(?:单刀双掷|双掷开关|转换开关)",
         "逐个挡位走通回路，核对悬空、短接和电源极性。"),
        (t, r"(?:外电阻|较大阻值|最大阻值).{0,55}保护.{0,12}电压表",
         "核对电压表实际端点，增大负载电阻可能升高端电压。")
    ]
    if "游标卡尺" in s:
        rules.append((t, r"(?:未估读|不估读|没有估读|应估读).{0,18}(?:扣|不得分|不给分)",
                      "定位到对应仪器。游标卡尺不估读，勿将记录位数与估读混淆。"))
    hits = []
    for src, pattern, message in rules:
        for m in re.finditer(pattern, src):
            snippet = src[max(m.start()-7,0):m.end()+8]
            if len(snippet)>55:
                snippet = snippet[:20]+"…"+snippet[-32:]
            hits.append(f"「{snippet}」 {message}")
    if len(re.findall(r"[qQ]=[|｜]?Δ[Φφ]", t))>=2:
        hits.append("解析多次从磁通变化求电荷。比较是否反复考同一推理。")
    return hits


def drag(a, b, distance, proposed, tol):
    """仅限从静止出发、恒定参数且 dv/dt=a-bv。SI 单位，命题者内部核验。"""
    if not all(math.isfinite(x) for x in [a,b,distance,proposed,tol]) or min(a,b)<=0 or min(distance,proposed,tol)<0:
        raise ValueError("a、b 应为正，位移、速率和绝对容差应非负")
    terminal = a/b
    if not math.isfinite(terminal) or terminal<=0:
        raise ValueError("数值超出范围")
    def x(v):
        if v >= terminal:
            return math.inf
        z = v / terminal
        return terminal/b * (-math.log1p(-z)-z)
    low, high = 0.0, terminal
    for _ in range(100):
        mid = (low+high)/2
        if x(mid) < distance:
            low = mid
        else:
            high = mid
    pred = (low+high)/2
    return pred, x(proposed), proposed < terminal and abs(pred-proposed)<=tol+1e-12


def wave(step, wavelength):
    """等间隔采样，取采样原点为零，单帧右行正弦波。构造空间镜像混叠。"""
    if not 0 < step < math.inf or not 0 < wavelength < math.inf:
        raise ValueError("间隔和波长须为正数")
    f = 1/wavelength
    n = math.floor(2*step*f)+1
    if 1/step>f and not math.isclose(1/step,2*f):
        n = 1
    return 1/(n/step-f), n


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def finish(data, student, teacher, previous=None):
    """一次合并结构、独立结果、误差、学科专项和文本线索。没有任意表达式求值。"""
    errors, notices = audit(data, previous)
    if not teacher.strip():
        raise ValueError("需要内部答案文本，即使只交学生卷")
    notices.extend(scan(student, teacher))
    verified = data.get("verify", {})
    if not isinstance(verified, dict):
        raise ValueError("verify 用题号作键")
    ids = {str(q[0]).strip() for q in data["items"]}
    # 只核对从正式数据导出的题首。二级小问使用括号，不识别为新题。
    prefix = re.compile(r"(?m)^[ \t]*(?:第[ \t]*)?(\d+)[ \t]*(?:题|[．、]|\.(?!\d))")
    if all(v.isdecimal() for v in ids):
        for src, role in ((student,"题面"),(teacher,"解析")):
            visible = set(prefix.findall(src))
            for absent in sorted(ids-visible, key=int):
                errors.append(f"{role}未找到第 {absent} 题，请核对是否漏题或内部题首格式不符")
    printed = {}
    for m in prefix.finditer(teacher):
        key_match = re.match(r"[ \t]*(?:[（(]\d+[ \t]*分[）)])?[ \t]*(?:答案[：:]?)?([A-D]{1,4})(?=[ \t。．，、,.\r\n]|$)",
                             teacher[m.end():m.end()+50])
        if key_match:
            printed[m[1]]=key_match[1]
    for key in verified.keys()-ids:
        errors.append(f"核验记录 {key} 未对应本卷题号")
    for ident, _, key, detail, _, _ in data["items"]:
        ident = str(ident).strip()
        if key!="解" and ident.isdecimal():
            if ident not in printed:
                errors.append(f"第 {ident} 题未读到教师版选项，核对内部解析题首")
            elif sorted(printed[ident])!=sorted(key[1:]):
                errors.append(f"第 {ident} 题教师版印为 {printed[ident]}，记录为 {key[1:]}，请同步")
        parts = verified.get(ident)
        need = len(detail) if key=="解" else 1
        if not isinstance(parts,list) or len(parts)!=need:
            errors.append(f"第 {ident} 题需要 {need} 条复算依据，覆盖所有顶层小问或子实验")
            continue
        for j, part in enumerate(parts,1):
            label = f"第 {ident} 题（{j}）"
            if isinstance(part,str):
                part=[part]
            if not isinstance(part,list) or not part or not isinstance(part[0],str):
                raise ValueError(label+" 缺少独立依据")
            note=part[0].strip()
            if len(note)<4 or re.fullmatch(r"(?:已经?|全部|核验|复核|验证|检查|无误|正确|通过|符合|完成|没有问题|[。，！\s])+",note):
                errors.append(label+" 须填写可复现的量、关系或反例，不能只写通过")
            for test in part[1:]:
                if not isinstance(test,list) or not test:
                    raise ValueError(label+" 检验数据须为列表")
                op = test[0]
                args = test[1:] if isinstance(op,str) else test
                if not all(type(x) in (int,float) and math.isfinite(x) for x in args):
                    raise ValueError(label+" 检验数据须为有限实数")
                if op=="drag" and len(args)==5:
                    v,s,ok=drag(*args)
                    if not ok:
                        errors.append(label+f" 位移与末速不相容，预期速率 {v:.8g} m/s，输入速率对应 {s:.8g} m")
                elif op=="wave" and len(args)==2:
                    alt,_=wave(*args)
                    notices.append(label+f" 另一个采样候选波长为 {alt:.8g}，检查完整条件能否排除所有额外解")
                elif len(args)==3 and not isinstance(op,str) and args[2]>=0:
                    given, derived, tol = args
                    if not math.isclose(given, derived, rel_tol=0, abs_tol=tol):
                        errors.append(label+f" 标示 {given:.10g}，独立复算 {derived:.10g}，超过绝对容差 {tol:.5g}")
                else:
                    raise ValueError(label+" 用 [标示值,复算值,绝对容差] 或带 drag、wave 的专项数组")
    return errors,notices


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    cmds = p.add_subparsers(dest="cmd", required=True)
    c = cmds.add_parser("check", help="核账、复核选项及检查相同的判断标签")
    c.add_argument("ledger")
    c.add_argument("--previous")
    f = cmds.add_parser("finish", help="一次综合检查，命题模型自行处理结果再交付")
    f.add_argument("ledger")
    f.add_argument("student")
    f.add_argument("teacher")
    f.add_argument("--previous")
    sc = cmds.add_parser("scan", help="从 UTF-8 题面与可选的解析中定位易错语句，命题模型复判")
    sc.add_argument("student")
    sc.add_argument("teacher", nargs="?")
    d = cmds.add_parser("drag", help="从静止开始、加速度为 a-bv 时的位移与速度核验")
    for k in ("a","b","distance","speed"):
        d.add_argument(k, type=float)
    d.add_argument("--tol", type=float, default=1e-6, help="速度允许的绝对误差")
    w = cmds.add_parser("wave", help="给等距单帧采样构造备选波长")
    for k in ("step","wavelength"):
        w.add_argument(k,type=float)
    args=p.parse_args()
    try:
        if args.cmd=="scan":
            s = Path(args.student).read_text(encoding="utf-8-sig")
            t = Path(args.teacher).read_text(encoding="utf-8-sig") if args.teacher else ""
            hits = scan(s,t)
            for hit in hits:
                print("请复核  "+hit)
            print(f"找到 {len(hits)} 处语言线索。仅作提醒，不能证明对错。")
            return 0
        if args.cmd in ("check","finish"):
            last=read(args.previous) if args.previous else None
            if last is not None and audit(last)[0]:
                raise ValueError("对照表本身有错误，先校正")
            if args.cmd=="finish":
                errors,warnings=finish(read(args.ledger),
                                       Path(args.student).read_text(encoding="utf-8-sig"),
                                       Path(args.teacher).read_text(encoding="utf-8-sig"),last)
                for t in errors:
                    print("修正后再定稿  "+t)
                for t in warnings:
                    print("模型需核实  "+t)
                print(f"记录错误 {len(errors)}，提示 {len(warnings)}。模型须结合题意与成图复判，不能据此认定物理正确。")
                return int(bool(errors))
            errors,warnings=audit(read(args.ledger),last)
            for t in errors:
                print("需修正  "+t)
            for t in warnings:
                print("请比较  "+t)
            print(f"结构错误 {len(errors)}，重复提示 {len(warnings)}。物理内容和成图须另审。")
            return int(bool(errors))
        if args.cmd=="drag":
            expected,dist,ok=drag(args.a,args.b,args.distance,args.speed,args.tol)
            print(f"给定位移对应速率 {expected:.9g} m/s，给定速率对应位移 {dist:.9g} m。"+
                  ("在容差内" if ok else "数据不相容"))
            return int(not ok)
        alt,n=wave(args.step,args.wavelength)
        print(f"备选波长 {alt:.9g}。取 k'＝2π×{n}/Δx－k，初相改为 π－φ。单帧等距点的位移相同，另查范围、时序和速度证据。")
        return 0
    except (ValueError, OSError, OverflowError, TypeError, ZeroDivisionError) as e:
        print("输入错误",e)
        return 2


if __name__=="__main__":
    sys.exit(main())

