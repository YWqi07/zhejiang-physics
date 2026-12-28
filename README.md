# 浙江高三物理命题 · zhejiang-physics

[原版稳定包 ZIP](https://github.com/YWqi07/zhejiang-physics/releases/latest/download/zhejiang-physics.zip) · [查看所有版本](https://github.com/YWqi07/zhejiang-physics/releases) · [反馈问题](https://github.com/YWqi07/zhejiang-physics/issues) · [原版 MIT 许可证](LICENSE)

## NBphysics 浙江高考物理命题与研题系统 · 联合预发布

**[下载联合版 ZIP](https://github.com/YWqi07/zhejiang-physics/releases/download/nbphysics-v1.0.0-rc.1/nbphysics-exam-design.zip)　·　[下载 .skill](https://github.com/YWqi07/zhejiang-physics/releases/download/nbphysics-v1.0.0-rc.1/nbphysics-exam-design.skill)　·　[1.0.0-rc.1 版本说明与校验值](https://github.com/YWqi07/zhejiang-physics/releases/tag/nbphysics-v1.0.0-rc.1)**

我们和 NBphysics 共同打造面向浙江高中物理教师的命题与研题系统。NBphysics 主导浙江卷研究、教材体系、绘图与排版，YWqi07 与 NBphysics 共同完善命题方法和科学性审查。

- **命题**　结合人教版六册教材、浙江选考同题位和 62 组命题方法，设计原创题、实验改编和分步评分。
- **绘图**　提供 21 类物理题图、49 份可修改的示例，涵盖仪表读数、实物连线、光路与空间装置。
- **审题**　只用学生可见的信息独立复算，检查临界等号、条件遗漏和可能的多解。
- **排版**　同一份题稿导出学生卷与教师卷，Word 可继续编辑公式，PDF 可直接打印。

### 选择安装包

联合版请下载上方的 `nbphysics-exam-design.zip`，解压后将 `nbphysics-exam-design` 文件夹放入宿主的技能目录。支持导入 `.skill` 的平台可选用同名技能包，两份内容相同，任选其一。GitHub 自动生成的 Source code 为本仓库源码快照。已有同名技能请先备份。

给 WorkBuddy 的安装提示词

```text
请帮我从 https://github.com/YWqi07/zhejiang-physics/releases/download/nbphysics-v1.0.0-rc.1/nbphysics-exam-design.zip 下载并安装 nbphysics-exam-design，先核对同一发布页的 SHA256SUMS.txt。保留已有的 zhejiang-physics。
```

原版 `zhejiang-physics` 的稳定下载地址保持不变。原版内容适用本仓库 MIT 许可证，联合版各部分的许可与来源见安装包内的 `THIRD_PARTY.md` 和 `LICENSE-YWqi07.txt`。以下使用说明针对原版。

## 创作理念

随着人工智能技术快速发展，AI 赋能教育已经成为重要趋势。本项目面向浙江物理高考，实现模拟题自动生成，希望借助 AI 降低教师命题、组卷的重复工作量，节省备课时间，助力教师把精力放在学情研判、教学设计和个性化辅导上，提升教学效率与教学质量。项目开源，欢迎大家一起迭代、完善，共同探索 AI 与中学物理教学结合的可行方案。

## 快速使用

1. 下载上方的安装包并解压，或从源码中取出 `zhejiang-physics` 文件夹。
2. 将这个文件夹复制到宿主的技能目录，确保下一层直接包含 `SKILL.md`。若已有自定义版本，先备份。
3. 在新会话中说明考点、难度、题量与分数。模型会在一次请求中完成命题、试做、修订和文件验收。

| 宿主 | 技能入口 |
| --- | --- |
| WorkBuddy | `~/.workbuddy/skills/zhejiang-physics/SKILL.md` |
| Codex | `~/.codex/skills/zhejiang-physics/SKILL.md` |

### 示例请求

> 用 zhejiang-physics 出一道 13 分的浙江高三物理电磁学综合题。学生要利用测量数据区分两种解释，再设计一次能检验结论的观测。请附图并给分步评分。

> 设计一套 90 分钟、100 分的浙江高三物理模拟卷。要求每题有物理图，计算题有独立得分入口，实验题考查误差和方案选择。

## 能得到什么

默认交付原题卷和教师解析各一份可编辑 DOCX 及其打印 PDF，另有一份 HTML 验收单。Word 正文、表格、公式和评分细则可编辑，题图为独立可替换图片。修改 Word 后要重新导出 PDF，原验收记录只对应修改前的文件。明确指定只要某一版本、格式或空白版式时按请求调整。

- **原创性**　从考点和关键判断出发，比较取证方式、过程转折与设问，避免机械换数。未进行全网查重。
- **条件与临界**　按学生实际可见的信息重解，寻找竞争解，检验事件顺序、边界等号、测量分量和有限时间可达性。
- **验收**　模型核对物理意义及最终页面，脚本比对输入记录、公式量纲、数值、图示、分数和成品。脚本只能检验已表达的约束，无法证明所有自然语言题目都正确。缺少导出或核验能力时会说明实际完成范围。

## 运行环境

教师使用时由具备文件、命令和图片查看能力的模型执行。下列说明供部署者与维护者使用。

- Python 3.9 或更新版本。文本检索和大部分检查只使用标准库。
- 绘图与文档生成需 Pillow、python-docx、pypdf。可在独立环境中安装 [依赖](requirements.txt)。中文字体可使用系统字体或 Noto Sans CJK。
- 排版需可用的 Microsoft Word 桌面版和 PowerShell，或 LibreOffice。可设置环境变量 `ZJ_SOFFICE` 指定导出程序。PDF 预览用 Poppler 的 pdftoppm，也可用 PyMuPDF。不同排版引擎应各自检查分页和公式。
- 本地检查不会主动上传试题。托管模型的数据处理方式由使用者所选宿主决定。请求最新试题需宿主提供网络检索能力。

## 查看方法与测试

[技能入口](zhejiang-physics/SKILL.md) · [条件与反例](zhejiang-physics/references/conditions.md) · [作图规则](zhejiang-physics/references/illustration.md) · [文件验收](zhejiang-physics/references/delivery.md) · [贡献说明](CONTRIBUTING.md)

在仓库根目录执行以下命令，无需打开 Office 即可测试示例、独立复算与故障拦截。

~~~sh
python -B -X utf8 zhejiang-physics/scripts/selftest.py
python -B -X utf8 zhejiang-physics/scripts/methods.py 波形 -n 2
~~~

## 资料说明

这是独立教学工具。内含自编方法、题型标签索引、最小演示题和公开参考链接，未打包教师原始讲义、整套真题、个人试卷、批阅记录或聊天内容。标签不能替代原题。查阅指定年份时请核对当次卷面和命题要求。详见[参考资料范围](zhejiang-physics/references/recent.md)。

## 许可与参与

本项目采用 [MIT 许可证](LICENSE)。外部链接指向的试卷、文章等资料由原权利人保留权利。欢迎通过 [Issues](https://github.com/YWqi07/zhejiang-physics/issues) 分享脱敏的教学反馈或物理反例，也欢迎按[贡献指南](CONTRIBUTING.md) 提交改进。
