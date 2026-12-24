# Campus Model · 校园三维建模

[English](README.en.md) · [白模操作手册](references/白模操作.md) · [建模与校对方法](references/制作手册.md) · [查看示例总图](docs/plan.svg)

[下载 Skill 安装包](https://github.com/qingwuzhongxuxieai-ship-it/campus-model/releases/download/v0.3.0/campus-model-skill.zip) · [v0.3.0 发行说明](https://github.com/qingwuzhongxuxieai-ship-it/campus-model/releases/tag/v0.3.0) · [MIT 许可证](LICENSE)

## v0.3.0 · 写实与自由视角

[写实与漫游操作](references/写实与漫游.md) · 按窗台、墙脚和屋面生成不均匀的旧化。单击画面，松开鼠标即可转头，Esc 退出。下图为公开材质库的 Blender 渲染。

![Facade](docs/patina.jpg)

## v0.2.0 · 参数化建筑

建筑.csv 可选两列：**类型**（教学楼、宿舍、食堂、体量；留空按名称推断）、**门向**（局部方位，如 南西 表示南门和西门；留空默认南，随楼栋旋转）。旧表仍可用。未匹配类型、层数未知、宽深不足 6 米或平均层高不足 2.6 米时保留基础体量。只要白模时把类型填为“体量”。

饰面按建筑 ID 挂在主体下。教学楼配分格窗和遮阳板，宿舍长边有阳台和护栏，食堂配宽玻璃窗、风管与排风机房。入口带雨棚、门扇、把手、外梯和扶手。多层楼含双跑折返楼梯、平台与扶手；在 Blender 中单独隐藏主体网格（不要隐藏子级），查看楼内楼梯。楼梯位置和立面均为程序推定，未建房间、贯通门洞或碰撞；输出后核对外挑构件与邻楼、道路和地面高差。不要把样式或默认门向当作现场证据。

![B12](docs/B12.jpg)

![B08](docs/B08.jpg)

![B07](docs/B07.jpg)

![B12 entrance](docs/B12-door.jpg)

![Stairs](docs/stairs.jpg)

![用奎文校区示例数据生成的三维体量示意图](docs/cover.png)

**在 Codex 里输入学校和校区名称，开始还原一座校园。** Campus Model 把校区总图、航拍和现场照片整理成可追溯的建筑台账，再用 Blender 生成可编辑的白模和带编号的总图。发现某栋楼不对时，可以按编号修订，不必从头重做。

它有两种用法：让 Codex 协助整理资料和校对模型，或直接用脚本把已有数据转换成三维场景。**校名是工作流的起点，不是几何数据。** 没有可靠尺度时先做相对布局，不会把猜测的尺寸当成实测值。

## 先看一个真实的修订

奎文校区的 **B13** 最初被当作四层内院楼。补到照片后，才确认它是一层报告厅。楼高由 14.29 米改为约 7.2 米，仍然标注为估算。你可以在 [建筑表](assets/奎文示例/建筑.csv)、[证据表](assets/奎文示例/证据.csv) 和 [修订表](assets/奎文示例/修订.csv) 中跟踪这次修正。

同一编号贯穿模型、地图与表格。比如，下次只需要说：

> B12 西侧门的台阶没有接到路。按这张照片调整，保留其他楼的布局，给我同机位对照。

## 方式一：作为 Codex Skill 使用

下载仓库并解压，或克隆到本地。**在含有 `SKILL.md` 的仓库根目录**打开 PowerShell，运行以下命令。只复制运行所需的文件；已有同名技能时会停止。

```powershell
$ErrorActionPreference = 'Stop'
$base = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$dest = Join-Path $base 'skills/campus-model'
if (Test-Path -LiteralPath $dest) { throw "已存在：$dest，请先检查版本。" }
$items = 'SKILL.md','LICENSE','agents','assets','references','scripts'
foreach ($item in $items) { if (!(Test-Path -LiteralPath $item)) { throw "缺少 $item，请在仓库根目录运行。" } }
New-Item -ItemType Directory -Path $dest -Force | Out-Null
Copy-Item -LiteralPath $items -Destination $dest -Recurse
```

在能够看到该技能的 Codex 会话中，直接输入：

```text
山东信息职业技术学院 奎文校区
```

若当前环境没有自动选择技能，可以显式调用：

```text
$campus-model 根据我提供的校区图、教学楼照片和已有台账，先生成北向编号图与可编辑体量白模。
标明哪些尺寸是估算值，列出最影响准确度的三处待核项。
```

安装命令不会修改你的全局指引。自动选择取决于宿主和对话上下文。技能优先检查已有工程；查询公开资料需要相应的联网条件。

## 方式二：不装 Codex，离线跑示例

本项目使用 **Blender 4.5.14 LTS** 做过完整验证，需要 glTF 导入导出功能。生成模型用 Blender 自带的 Python，不用另装依赖。在仓库根目录运行：

```powershell
& '.\scripts\生成白模.ps1' -Project '.\assets\奎文示例' -OutDir '.\out\demo-01'
```

如果使用便携版，在命令末尾追加 `-Blender 'D:\Blender\blender.exe'`，换成你的实际路径。也可以直接调用 Blender：

```sh
blender -b --factory-startup --python-exit-code 1 -P scripts/campus.py -- "assets/奎文示例" "out/demo-02"
```

输出路径须为**尚未存在的新目录**，重跑时换一个版本号。示例包含 34 组建筑体量、61 段道路和 9 个场地面。34 组包括分翼、附楼与连廊，不代表 34 栋独立建筑。

| 输出文件 | 用途 |
| --- | --- |
| `编号总图.svg` | 北向上总图，核对编号、位置、楼距和道路 |
| `体量白模.blend` | 分组编辑的 Blender 场景，含正射和鸟瞰相机 |
| `体量白模.glb` | 用于三维预览或接入其他工具的基础模型 |
| `回读检查.txt` | 两种模型分别重开后的建筑编号、角点核对结果及输入摘要 |

> 封面用示例模型另做配色、灯光和底座展示。树木和精确碰撞属于后续工作。回读一致只说明数值在导出前后一致，不代表现场测量精度。

## 换成自己的学校

1. 把 [空白项目](assets/空白项目/) 复制到仓库外，保留表头与 UTF-8 编码。
2. 在 `场地.json` 填校区、原点、校界、道路和运动区。沿东、北、上分别为 +X、+Y、+Z，单位为米。
3. 在 `建筑.csv` 按体块填写中心坐标、基底标高、宽深高与旋转。给主楼、分翼、连廊分配稳定的 ID。复杂平面用多个体块表达。
4. 用证据、机位、修订三张表记录不确定性。先核对从校门到教学楼的路线，再开始精修。参见 [两栋楼的最小输入示例](references/白模操作.md)。

只有 `场地.json` 与 `建筑.csv` 参与几何生成。其他表用于人工校对。只检查数据或运行测试时，可用普通 Python 3.10+，不需要 Blender：

```sh
python -B scripts/campus.py "assets/奎文示例"
python -B -m unittest discover -s tests -v
```

## 反馈与示例范围

反馈建模问题时请给出建筑 ID、预期结果、实际结果和最小复现数据。不要在公开 Issue 中附带个人信息、凭据或未获准分享的照片。

示例来自山东信息职业技术学院奎文校区的独立建模实践，使用局部相对坐标和估算尺寸，并非学校官方模型或测绘成果。仓库不含原始航拍、校方全景、现场照片及历史漫游工程。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。示例中的学校名称用于标识建模对象，仓库不含第三方原始地图、照片或校方全景素材。
