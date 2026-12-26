"""离线回归测试。仅写临时目录，不要求安装 Word 或文档库。"""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.dont_write_bytecode=True
import audit
import figures
import publish
import solve
import limits
import original
import physics

class Physics(unittest.TestCase):
    def test_intercept_before_exit(self):
        text="正离子多次经过磁场与电场，遇挡板吸收。经过N次磁场偏转后打在屏上，求总时间范围。"
        self.assertIn("末段终点",solve.condition_tests(text))
        self.assertFalse(solve.condition_tests(text.replace("打在屏上","首次打在屏上(L,0)点")))
        self.assertIn("参数范围",physics.topics(text))
        with self.assertRaisesRegex(ValueError,"units"):
            physics.validate({"parts":[],"cases":{k:["正离子","临界结论","当半径增大时先碰板而不能到终点"] for k in physics.topics(text)}},
                             text,"临界结论",solve.cite,solve.fact)

    def test_observable(self):
        self.assertIn("触发条件",physics.gaps("只有当红灯亮时，系统才会触发。"))
        self.assertFalse(physics.gaps("指针首次达到刻线时立即报警，其他状态不报警。"))
        alarm="导体棒在导轨上进入磁场后，判断能否在有限时间内触发报警。"
        self.assertIn("停止判据",physics.topics(alarm))
        self.assertNotIn("停止时刻",physics.gaps(alarm))
        s="导体棒跨在两导轨上。区Ⅰ磁场垂直纸面向里，区Ⅱ方向未知。由电流测区Ⅱ磁感应强度的大小和方向。"
        self.assertIn("磁场定向",solve.condition_tests(s))
        self.assertIn("磁场定向",solve.condition_tests(s+"\nA．区Ⅱ磁场垂直于纸面",True))
        self.assertFalse(solve.condition_tests(s+"两区磁场均垂直于纸面。"))
        self.assertFalse(solve.condition_tests(s+"能否唯一确定？"))
        self.assertIn("停止时刻",solve.condition_tests(s+"不计摩擦，撤去外力，恰好停在指定位置。"))
        self.assertFalse(solve.condition_tests(s+"区Ⅱ磁场垂直纸面，求趋近的极限位置。"))

    def test_endpoint(self):
        ok=[["a<x","100","左量相等时恰好触板"],["x≤b","110","恰在末端恰能被记录"]]
        physics.edges("a<x≤b",ok,solve.fact)
        physics.edges("N>p",[["N>p","001","临界值导致轨迹相切"]],solve.fact)
        for t,rows in [("a<x≤b",ok[:1]),("r≤h",[["r≤h","100","相切吸收不可通过"]]),
                       ("x>y",[["x>y","011","区间方向需要判断"]])]:
            with self.assertRaises(ValueError):
                physics.edges(t,rows,solve.fact)

    def test_dimensions(self):
        physics.units([["路程上限","4*d*(n-1)/v",{"d":"m","v":"m/s","n":"one"},"s"]],"路程上限对应时间")
        physics.units([["回旋周期","2*pi/(k*B)",{"k":"C/kg","B":"T"},"s"]],"回旋周期")
        for expr in ["4*k*d/v","4*d/v+d","unknown(d)","v.__class__","v**500"]:
            with self.assertRaises(ValueError):
                physics.units([["时间式",expr,{"k":"C/kg","d":"m","v":"m/s"},"s"]],"时间式")

    def test_braking(self):
        values=[0.20,0.4,0.8,0.6,[[1,0.5],[-0.5,0.4]]]
        result=limits.brake(values,"0.60 m/s")
        self.assertIn("累计 0.35 C",result)
        self.assertIn("净电荷 0.15 C",result)
        for bad in [values[:3]+[0.4,values[-1]],values[:4]+[[[1,.6],[0,.2]]]]:
            with self.assertRaises(ValueError):
                limits.brake(bad,"0.60 m/s")
        with self.assertRaises(ValueError):
            limits.brake(values,"0.50 m/s")
        self.assertIn("brake",limits.required("导体棒在磁场中沿导轨自由滑动，求极限位置对应初速"))

    def test_all_measurements(self):
        ans="净电荷为0 C，累计量0.35 C，末速度为−0.20 m/s"
        tests=[["0 C","1-1",0],["0.35 C",".25+.1",0],["−0.20 m/s","-1/5",0]]
        physics.coverage(ans,tests)
        solve.numbers(tests,ans,"逐量")
        with self.assertRaisesRegex(ValueError,"未逐项"):
            physics.coverage(ans,tests[:-1])

    def test_negative_axis(self):
        try:
            import PIL
        except ImportError:
            self.skipTest("需在含 Pillow 的出卷环境检查跨零图")
        import diagrams
        plot=dict(x_y=["t / s","v / (m/s)"],xticks=[0,1,2,3,4],yticks=[-2,2],
                  mode="line",points=[[0,2],[4,-2]])
        im=diagrams.render(dict(size=[400,200],plot=plot),10)
        # 所有横向连续墨迹中最长者应位于 v＝0，即上下端刻度的正中间。
        def ink(y):
            row=im.crop((0,round(y*im.height/200),im.width,round(y*im.height/200)+1))
            return row.histogram()[0]
        self.assertGreater(ink((36+165)/2),im.width*.60)
        self.assertLess(ink(165),im.width*.15)

    def test_full_paper_without_diagrams(self):
        data={"questions":[{"id":i,"student":["读数据",{"table":[["x","t"],["2","1"]]}]} for i in range(1,19)]}
        for item in data["questions"]:
            with self.assertRaisesRegex(ValueError,"缺物理图"):
                figures.coverage({"questions":[item]})

    def test_controlled_comparison(self):
        s="正方形线框匀速进入磁场，边界平行框边，安培力大小为多少？"
        self.assertIn("入场方向",solve.condition_tests(s))
        self.assertFalse(solve.condition_tests("沿磁场边界法线平移。"+s))
        s="粒子在磁场中沿圆弧运动，时间是否与速率无关？"
        self.assertIn("比较基准",solve.condition_tests(s))
        self.assertFalse(solve.condition_tests("固定弦长，首次到达。"+s))
        self.assertIn("周期精度",solve.condition_tests("同步卫星运行周期小于24 h。"))

    def test_gas(self):
        self.assertIn("gas",limits.required("理想气体的压强随体积线性变化且向外放热"))
        with self.assertRaisesRegex(ValueError,"平动下限"):
            limits.gas(1e5,.003,2e5,.001,-400,-100,"classical")
        with self.assertRaisesRegex(ValueError,"第一定律"):
            limits.gas(1e5,.003,2e5,.001,-450,-100,"mono")
        self.assertIn("-150 J",limits.gas(1e5,.003,2e5,.001,-450,-150,"mono"))
        self.assertIn("250 J",limits.gas(2e5,.001,1e5,.003,550,250,"classical"))

    def test_spectrum(self):
        args=[3.2e-27,6e-30,1.6e-19,1e4,.20,.40,.002]
        with self.assertRaisesRegex(ValueError,"未达到"):
            limits.spectrum(*args,1e4,.20,.40,.00039)
        with self.assertRaisesRegex(ValueError,"超过量程"):
            limits.spectrum(*args,4e4,.20,.40,.00030)
        self.assertIn("不能分辨",limits.spectrum(*args,1e4,.20,.40,.00015))
        self.assertIn("改进后",limits.spectrum(*args,1.18e6,.2,2.20,.002))

    def test_readback(self):
        plan=dict(kind="plot",axes=["t/s","v/(m/s)"],points=[[0,0],[2,3]])
        figures.compare(plan,plan)
        for bad in [dict(axes=["t/s","x/m"]),dict(points=[[0,0],[2,-3]])]:
            with self.assertRaises(ValueError):
                figures.compare(plan,{**plan,**bad})
        meter=dict(kind="instrument",unit="mm",reading=.4,step=.01,tolerance=.001)
        figures.compare(meter,meter)
        with self.assertRaises(ValueError):
            figures.compare(meter,{**meter,"reading":.9})

    def test_similar_models(self):
        self.assertTrue(original.recurring("碰后甲球反弹，发生一维碰撞，乙原来静止"))
        self.assertTrue(original.recurring("方形线框进入磁场，求安培力"))
        self.assertTrue(original.recurring("质谱仪测离子经加速电压后的分辨能力"))

    def test_steady(self):
        s="喷口竖直向上喷出水流，空中水的总质量？"
        self.assertEqual(set(solve.condition_tests(s)),{"时段","范围"})
        self.assertFalse(solve.condition_tests(s+"只计稳态时上升部分。"))
        self.assertTrue(solve.condition_tests(s+"\nA．若稳态时只计上升部分",True))

    def test_meter(self):
        s="（1）选择器材\nA．秒表 B．卡尺\n（2）为减小误差，采用内接还是外接？"
        self.assertIn("仪表",solve.condition_tests(s))
        self.assertIn("仪表",solve.condition_tests(s+"电压表内阻2500 Ω"))
        self.assertFalse(solve.condition_tests(s+"电压表内阻2500 Ω，电流表内阻0.5 Ω，待测约5 Ω"))
        self.assertLess(0.001,5**2/(2500+5))
        self.assertLess(5**2/(2500+5),0.5)

    def test_wedge(self):
        stem="从光滑斜面底端进入水平面后与静止物体碰撞。"
        self.assertIn("交界",solve.condition_tests(stem))
        self.assertFalse(solve.condition_tests(stem+"经随斜面运动的平滑短圆弧过渡。"))
        # 直段末端的相对速度沿斜面，对地竖直分量不能抹掉。
        expr="sqrt(2*10*0.6/(0.6**2*2+3*0.2**2))*sqrt(2)*0.6"
        solve.numbers([["3.21 m/s",expr,0.005]],"3.21 m/s","末速")
        with self.assertRaises(ValueError):
            solve.numbers([["3.00 m/s",expr,0.005]],"3.00 m/s","末速")

    def test_arc(self):
        s="离子垂直进入匀强磁场，已知入点与落点之间的距离求比荷。"
        self.assertIn("偏角",solve.condition_tests(s))
        self.assertFalse(solve.condition_tests(s+"偏转半周后出射。"))
        arc=dict(kind="arc",v=[1,0],turn=1,angle=180)
        ok=dict(start=[0,0],center=[0,5],end=[0,10],v=[1,0])
        figures.compare(arc,ok)
        for bad in [dict(center=[5,0],end=[10,0]),dict(v=[-1,0]),dict(end=[0,11]),dict(end=[5,5])]:
            with self.assertRaises(ValueError):
                figures.compare(arc,{**ok,**bad})

    def test_frame(self):
        plan=dict(kind="frame",v=[1,0],first=["c","d"])
        seen=dict(v=[1,0],points=dict(a=[0,1],b=[0,0],c=[1,0],d=[1,1]))
        figures.compare(plan,seen)
        with self.assertRaises(ValueError):
            figures.compare({**plan,"first":["a","b"]},seen)
        q=dict(id=1,student=["从 ab 边刚进入到完全进入磁场",{"image":"x","figure":plan}])
        q["student"][1]["caption"]="入场图"
        with self.assertRaisesRegex(ValueError,"起始边"):
            figures.template({"questions":[q]},["student"])

    def test_circuit(self):
        plan=dict(kind="circuit",nets=["E+ A+","A- R1","R2 E-"],
                  devices=dict(E="E+ E-",A="A+ A-",R="R1 R2"),loop=["E","A","R"])
        figures.compare(plan,["R1 A-","R2 E-","A+ E+"])
        for wrong in (["E+ A+","A- R1","R2","E-"],["E+ A+","A- R1 R2 E-"]):
            with self.assertRaises(ValueError):
                figures.compare(plan,wrong)
            with self.assertRaises(ValueError):
                figures.compare({**plan,"nets":wrong},wrong)

    def test_arithmetic(self):
        for expr in ("1.0","2**200","float(1)","a[0]","abs(1e400)","open('x')","sqrt(-1)"):
            with self.assertRaises(ValueError):
                solve.compute(expr)
        self.assertAlmostEqual(solve.compute("sin(pi/2)+sqrt(9)"),4)
        with self.assertRaises(ValueError):
            solve.cite("1.0 Ω","−11.0 Ω","结果")
        with self.assertRaises(ValueError):
            solve.numbers([["3.0 V","2+2",1]],"3.0 V","公差")
        self.assertFalse(audit.drag(5,0.5,12,8,0.05)[2])
        self.assertTrue(audit.drag(5,25/24,0.90,2.4,0.05)[2])
        self.assertAlmostEqual(audit.wave(0.25,1)[0],1/3)

class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.job=Path(tmp.name).resolve()
        assets=Path(__file__).resolve().parents[1]/"assets"
        for a,b in [("example.json","paper.json"),("example-proof.json","proof.json"),("example.png","example.png")]:
            shutil.copyfile(assets/a,self.job/b)
        self.doc=audit.read(self.job/"paper.json")

    def test_example(self):
        paper,template=solve.visible(self.job,self.doc)
        self.assertNotIn("teacher",paper["questions"][0])
        self.assertNotIn("ledger",paper)
        self.assertNotIn("识别参数可否分离",str(paper))
        publish.source(self.job)
        self.doc["questions"][0]["teacher"][0]=self.doc["questions"][0]["teacher"][0].replace("1.0 Ω","11.0 Ω")
        with self.assertRaisesRegex(ValueError,"数字引文|结论"):
            solve.check(self.job,self.doc)

    def test_stale(self):
        self.doc["questions"][0]["student"][2]["table"][1][0]="4.2"
        with self.assertRaisesRegex(ValueError,"重解"):
            solve.check(self.job,self.doc)

    def test_cases_bound_to_text(self):
        doc=self.doc
        q=doc["questions"][0]
        q["student"][0]+="若在测试台上加装绝缘挡板，接触即断路。"
        q["teacher"][1]+="适用条件 r<h。"
        _,proof=solve.visible(self.job,doc)
        p=audit.read(self.job/"proof.json")
        p["1"]["version"]=proof["1"]["version"]
        p["1"]["parts"][1]["answer"]="适用条件 r<h"
        publish.save(self.job/"proof.json",p)
        with self.assertRaisesRegex(ValueError,"物理情形"):
            solve.check(self.job,doc)
        p["1"]["cases"]={"临界接触":["接触即断路","适用条件 r<h","达到等号时挡板使得电路断开，原测量失效"]}
        publish.save(self.job/"proof.json",p)
        with self.assertRaisesRegex(ValueError,"edges"):
            solve.check(self.job,doc)
        p["1"]["parts"][1]["edges"]=[["r<h","100","相等时开关断开"]]
        publish.save(self.job/"proof.json",p)
        self.assertEqual(len(solve.check(self.job,doc)["1"]["_limits"]),2)
        q["teacher"][1]=q["teacher"][1].replace("r<h","r≤h")
        with self.assertRaisesRegex(ValueError,"临界接触"):
            solve.check(self.job,doc)

    def test_incomplete(self):
        p=audit.read(self.job/"proof.json")
        p["1"]["parts"].pop()
        publish.save(self.job/"proof.json",p)
        with self.assertRaisesRegex(ValueError,"覆盖"):
            publish.source(self.job)

    def test_subexperiments(self):
        items="（1）①甲\n②乙\n（2）试接\n①丙\n②丁"
        slots=solve.tasks(items,2,"学生")
        self.assertEqual(list(slots),["1①","1②","2①","2②"])
        self.assertNotIn("乙",slots["2①"])
        proofs={"parts":[dict(slot=k,challenge=v.strip()) for k,v in slots.items()]}
        self.assertEqual(solve.summaries(proofs,2),["甲 / 乙","丙 / 丁"])
        with self.assertRaises(ValueError):
            solve.tasks(items.replace("②丁","③丁"),2,"教师")

    def test_negative_choice(self):
        row=[1,3,"单B","B","鉴别错误选项","回归测试"]
        ex=self.doc["questions"][0]
        q={"id":1,"student":["如图，选项中错误的是",ex["student"][1],"A．甲 B．乙 C．丙 D．丁"],"teacher":["B。错误项为乙。"],"design":ex["design"]}
        doc={"title":"模拟","requirements":["选择"],"questions":[q],"ledger":{"total":3,"items":[row]}}
        _,proof=solve.visible(self.job,doc)
        proof["1"].update(ask="错",truth="1011",given="错误的是",challenge="三项成立仅乙不成立",images={"第 1 题图":"电流表与电阻箱串联"},
                          why=[k+"的物理关系已逐项比对" for k in "甲乙丙丁"])
        publish.save(self.job/"paper.json",doc)
        publish.save(self.job/"proof.json",proof)
        publish.source(self.job)
        for attr,value in [("truth","1111"),("truth","1001"),("ask","对")]:
            wrong=copy.deepcopy(proof)
            wrong["1"][attr]=value
            publish.save(self.job/"proof.json",wrong)
            with self.assertRaises(ValueError):
                publish.source(self.job)
        publish.save(self.job/"proof.json",proof)
        q["teacher"][0]="A。误印"
        publish.save(self.job/"paper.json",doc)
        with self.assertRaisesRegex(ValueError,"印为"):
            publish.source(self.job)

    def test_table_or_teacher_image_is_not_a_figure(self):
        q=self.doc["questions"][0]
        q["teacher"].append(q["student"].pop(1))
        with self.assertRaisesRegex(ValueError,"缺物理图"):
            solve.visible(self.job,self.doc)

    def test_independent_experiments(self):
        self.doc["questions"][0]["student"][0]+="以下两个独立实验。"
        with self.assertRaisesRegex(ValueError,"各需"):
            figures.coverage(self.doc)

    def test_figure_evidence(self):
        p=audit.read(self.job/"proof.json")
        p["1"]["images"]={}
        publish.save(self.job/"proof.json",p)
        with self.assertRaisesRegex(ValueError,"独立读图"):
            publish.source(self.job)

    def test_copy_image(self):
        q=copy.deepcopy(self.doc["questions"][0])
        q["id"]=2
        q["student"][1]["caption"]="第 2 题图"
        self.doc["questions"].append(q)
        self.doc["ledger"]["items"].append([2,4,"解",[2,2]])
        with self.assertRaisesRegex(ValueError,"图片相同"):
            solve.visible(self.job,self.doc)

    def test_disguised_copy(self):
        old=copy.deepcopy(self.doc)
        old["questions"][0]["student"][0]+=" 31.0 Ω"
        self.doc["questions"][0]["student"][0]+=" 42.0 Ω"
        self.doc["questions"][0]["design"]["task"]="换数字后直接比较结果"
        with self.assertRaisesRegex(ValueError,"去数值"):
            original.review(self.doc,old)

    def test_unchanged_solution(self):
        old=copy.deepcopy(self.doc)
        old["questions"][0]["student"]=["完全不同的包装"]
        with self.assertRaisesRegex(ValueError,"结构"):
            original.review(self.doc,old)

    def test_standard_paper(self):
        data={"total":100,"format":18,"items":[]}
        for i,marks in enumerate([3]*10+[4]*3+[14,8,11,12,13],1):
            key,detail=("单A","A") if i<=10 else ("选BC","BC") if i<=13 else ("解",[marks])
            data["items"].append([i,marks,key,detail,str(i),"测试"])
        self.assertFalse(audit.audit(data)[0])
        data["items"][-1][3]=[12]
        self.assertTrue(audit.audit(data)[0])

if __name__=="__main__":
    unittest.main(verbosity=2)

