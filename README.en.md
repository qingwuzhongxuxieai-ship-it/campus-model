# Campus Model

[中文说明](README.md) · [Example site plan](docs/plan.svg) · [Modeling guide in Chinese](references/制作手册.md)

[Download the skill](https://github.com/qingwuzhongxuxieai-ship-it/campus-model/releases/download/v0.3.0/campus-model-skill.zip) · [v0.3.0 release notes](https://github.com/qingwuzhongxuxieai-ship-it/campus-model/releases/tag/v0.3.0) · [MIT license](LICENSE)

## v0.3.0 · Weathered materials and free look

Run scripts/生成写实.ps1 with -Project ./assets/奎文示例 -OutDir ./out/look. Click once and move without holding a button. Esc releases the pointer. Cycles preview with the portable library:

![Facade](docs/patina.jpg)

## v0.2.0 · Building presets

Optional 建筑.csv fields: 类型 (教学楼 / 宿舍 / 食堂 / 体量) and 门向 (local entrance sides, e.g. 南西 for south and west). Defaults: infer type from name, face south. Unsupported or underspecified blocks retain simple massing. Hide only the parent mesh to inspect the internal stair flights. The facades and stairs are illustrative, not walkable interiors.

![B12](docs/B12.jpg)

![B08](docs/B08.jpg)

![B07](docs/B07.jpg)

![B12 entrance](docs/B12-door.jpg)

![Stairs](docs/stairs.jpg)

![Kuiwen campus massing model rendered from the included example](docs/cover.png)

**Turn campus references into an editable Blender massing model.** Start with a school and campus name in Codex, or run the generator offline on an existing site plan and building schedule. Each building or wing keeps the same ID in the table, the site plan and the 3D scene.

A campus name starts the research and modeling workflow. It does not supply measurements. The generator takes calibrated coordinates, not photographs. The skill instructions, example data and column names are in Chinese.

## Try it without Codex

With Blender available on your PATH, run this from the repository root. The output directory must not already exist.

```sh
blender -b --factory-startup --python-exit-code 1 -P scripts/campus.py -- "assets/奎文示例" "out/demo-01"
```

On Windows you can also use the PowerShell launcher. Pass `-Blender` with the executable path for a portable installation.

```powershell
& '.\scripts\生成白模.ps1' -Project '.\assets\奎文示例' -OutDir '.\out\demo-02'
```

Tested with Blender 4.5.14 LTS and its glTF importer/exporter. The included example produces 34 building groups, 61 road segments and 9 site surfaces. Open the resulting BLEND, GLB, north-up SVG plan or text report. The script reopens both 3D files and checks building IDs and corner coordinates. This is an export consistency test, not a survey accuracy guarantee.

## Use with Codex

Create a new folder named `campus-model` in your Codex skills directory (typically `~/.codex/skills/`). Copy `SKILL.md`, `LICENSE`, `agents/`, `assets/`, `references/` and `scripts/` into it. Do not overwrite an existing installation. In a session where the skill is available, send a school and campus name, or invoke it explicitly:

```text
$campus-model Start with 山东信息职业技术学院 · 奎文校区.
Use the example data. Generate a numbered site plan and an editable massing model.
Separate confirmed features from estimated dimensions.
```

The host controls implicit selection. The repository does not replace your global instructions.

## Adapt the data

Copy [the blank project](assets/空白项目/) outside the repository. Fill in `场地.json` (site, origin, boundary, roads and sports areas) and `建筑.csv` (IDs, centers, dimensions, rotation and sources). Use meters with X east, Y north and Z up. The other three tables track evidence, camera views and revisions. The [input guide](references/白模操作.md) includes a two-building example.

For example, the evidence for **B13** corrected an assumed four-story building to a single-story auditorium. Its 7.2 m height remains an estimate. See the [revision log](assets/奎文示例/修订.csv).

To run the input checks and tests without Blender, use Python 3.10+:

```sh
python -B scripts/campus.py "assets/奎文示例"
python -B -m unittest discover -s tests -v
```

The cover is a presentation render with custom lighting, colors and base. Vegetation, detailed materials and interactive navigation are separate production steps. This independent example uses approximate local coordinates and includes no source photography or official campus model.

## License

[MIT](LICENSE). Campus names identify the example. Third-party source maps, photos and panoramas are not included.
