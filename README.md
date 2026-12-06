# unity-build-size

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)

Answer "why is my Unity build this big?" from a terminal: read the Build Report in
`Editor.log`, scan a built player folder, or compare two builds to see exactly what
grew.

No dependencies. It reads the numbers Unity already wrote and turns them into a table
you can act on.

```console
$ unity-build-size ~/Library/Logs/Unity/Editor.log
unity-build-size 0.1.2
/Users/me/Library/Logs/Unity/Editor.log  build 2 of 2  line 48,721

Uncompressed usage by category
  Textures               2.6 MB   21.4%
  Meshes               512.0 KB    4.1%
  Animations           102.4 KB    0.8%
  Sounds               409.6 KB    3.3%
  Shaders              204.8 KB    1.6%
  Other Assets         716.8 KB    5.8%
  Levels                 1.1 MB    9.0%
  Scripts              614.4 KB    4.9%
  Included DLLs        409.6 KB    3.3%
  File headers         307.2 KB    2.5%
  Total User Assets      6.9 MB  56.8%
  Complete build size   12.1 MB

Used assets (top 5 of 13)
    1.4 MB  11.5%  Assets/Art/Environment/ground_albedo_4k.png
    1.1 MB   9.0%  Assets/Scenes/Main.unity
  614.4 KB   4.9%  Assets/Art/Environment/ground_normal_4k.png
  512.0 KB   4.1%  Assets/Art/Characters/hero_mesh.fbx
  409.6 KB   3.3%  Assets/Audio/music_theme.ogg
  … 8 more
```

## Why

Unity's Build Report is good and almost nobody reads it, because it lands in a log file
between compiler noise and license chatter, as a fixed-width table with binary units.
When a WebGL build grows by 30 MB between two commits, the answer is already in there —
just not in a form anyone wants to diff by hand.

This tool prints the same numbers as a clean table, keeps Unity's own percentages, and
answers the two questions that actually come up:

- **What is in this build?** categories, totals, biggest assets.
- **What changed since the last build?** category and asset level deltas, as a table and
  as JSON for CI.

## Install

Not on PyPI yet, so install it from this repository:

```console
pip install git+https://github.com/Gamttae/unity-build-size
```

Or run it from a checkout with no install step:

```console
git clone https://github.com/Gamttae/unity-build-size
PYTHONPATH=unity-build-size/src python -m unity_build_size Editor.log
```

Requires Python 3.9 or newer. No third-party packages.

## Usage

### Read an Editor.log

```console
unity-build-size Editor.log
```

The log holds every build of the session. The last one is shown by default; `--build 1`,
`--build 3` or `--build all` pick others.

Where the log is:

| Platform | Path |
| --- | --- |
| macOS | `~/Library/Logs/Unity/Editor.log` (Unity 6.5+ also `<project>/Logs/Editor.log`) |
| Windows | `%LOCALAPPDATA%\Unity\Editor\Editor.log` |
| Linux | `~/.config/unity3d/Editor.log` |

A Build Report is only written when the player build actually runs — from **File > Build
Settings**, or with `-batchmode -quit -buildTarget …` in CI. A log from an editor session
that never built anything has no report, and the tool says so.

### Scan a built folder

```console
$ unity-build-size --dir Builds/WebGL
unity-build-size 0.1.2
WebGL  1,284 files, 68.5 MB

  compressed files  41.2 MB  (60.1% of the folder)

By type
  Textures      31.2 MB  45.6%
  Sounds         8.4 MB  12.3%
  Data           19.1 MB  27.9%
  Web runtime     6.2 MB   9.1%
  …

Largest files (top 5 of 1,284)
  41.2 MB  60.1%  Build/WebGL.data.gz  [compressed]
   6.2 MB   9.1%  Build/WebGL.wasm
   1.1 MB   1.6%  Build/WebGL.framework.js.gz  [compressed]
 320.0 KB   0.5%  StreamingAssets/level1.bundle
   4.1 KB   0.0%  index.html
```

Files are grouped by extension into Build Report style categories (Textures, Meshes,
Sounds, Shaders, Scripts, Fonts, Scenes, Asset bundles, …). `.gz`, `.br` and `.unityweb`
wrappers are counted as compressed and grouped by what is inside them.

`--dir` can be repeated to add several folders into one total.

### Compare two builds

```console
$ unity-build-size --diff old/Editor.log Editor.log
unity-build-size 0.1.2
diff  old/Editor.log (build 2, complete build size) -> Editor.log (build 2, complete build size)

  12.1 MB -> 14.1 MB   +2.0 MB  (+16.5%)

By category
  Textures         2.6 MB ->   3.1 MB  +512.0 KB   +19.2%
  Meshes         512.0 KB ->   1.0 MB  +512.0 KB  +100.0%
  Sounds         409.6 KB ->   1.5 MB    +1.1 MB  +275.0%
  …

Growth (top 3 of 10)
  +2.2 MB  new -> 2.2 MB      Assets/Scenes/Level1.unity
  +1.8 MB  new -> 1.8 MB      Assets/Art/Tiles/tileset_atlas.png
  +1.2 MB  new -> 1.2 MB      Assets/Audio/level1_theme.wav

Savings (top 3 of 13)
    -1.4 MB  1.4 MB -> removed  Assets/Art/Environment/ground_albedo_4k.png
    -1.1 MB  1.1 MB -> removed  Assets/Scenes/Main.unity
  -614.4 KB  614.4 KB -> removed  Assets/Art/Environment/ground_normal_4k.png
```

Either side may be a log or a folder, so "did the build folder really shrink?" works
too:

```console
unity-build-size --diff Builds/WebGL-old Builds/WebGL-new
```

This is the check that catches a 4K texture sneaking back into a mobile build, or a
debug `.pdb`/`.mdb` file shipping in a release.

### JSON

`--json` prints the same data as structured output for CI, dashboards or a size budget
check:

```console
$ unity-build-size Editor.log --json
{
  "tool": "unity-build-size",
  "mode": "log",
  "builds": 2,
  "reports": [
    {
      "source": "Editor.log",
      "build": 2,
      "builds": 2,
      "line": 48721,
      "complete_build_size": 12687770,
      "total_user_assets": 7235174,
      "categories": [
        {"name": "Textures", "bytes": 2726298, "percent": 21.4},
        …
      ],
      "assets": [
        {"path": "Assets/Art/Environment/ground_albedo_4k.png", "bytes": 1468006, "percent": 11.5},
        …
      ]
    }
  ]
}
```

A CI budget check that fails the build when it grows by more than 5 MB — one command,
no JSON parsing:

```console
unity-build-size --diff baseline.log Editor.log --max-delta 5MB
```

The table (or `--json`) still prints; when the total grew past the budget the reason,
the totals and the largest contributor go to **stderr** and the exit code is `1`, so a
CI step fails with a readable log line.

```console
$ unity-build-size --diff baseline.log Editor.log --max-delta 1MB
…table…
unity-build-size: build grew by +2.0 MB, over the --max-delta budget of 1.0 MB
  12.1 MB -> 14.1 MB  (+2.0 MB)
  largest growth: +2.2 MB  Assets/Scenes/Level1.unity
  raise --max-delta or shrink the build to pass this gate
$ echo $?
1
```

`--max-delta` is measured on the **whole build**, not on one category or one asset: the
complete build size when the report prints it, otherwise total user assets (or the sum of
the category table), and for a folder scan the sum of every file. A category that grows
while another shrinks can therefore still pass the gate; use the category table when you
need a per-category ceiling.

`--max-delta` takes the same units as Unity (`b`, `kb`, `mb`, `gb`, binary), with or
without a space. With `--json` the diff also carries `max_delta_bytes` and
`over_budget`. It works for `--diff` between two logs, two folders, or one of each.

Exit codes: `0` OK, `1` the `--max-delta` gate failed, `2` usage error. A diff that
shrank is always within budget.

### Options

| Option | Default | Meaning |
| --- | --- | --- |
| `LOG` | — | Editor.log to read. |
| `-d`, `--dir DIR` | — | Scan a built player folder instead (repeatable). |
| `--diff OLD NEW` | — | Compare two builds; each may be a log or a folder. |
| `--max-delta SIZE` | — | With `--diff`, exit `1` when total growth exceeds this size (e.g. `5MB`). |
| `--build WHICH` | `last` | `last`, `all`, or a 1-based build number. |
| `-n`, `--top N` | `15` | Assets listed (`0` = all). |
| `--json` | off | Machine-readable output. |

## What it reads

Unity has printed the Build Report in three shapes over the years, and all are handled:

```
Build Report
Uncompressed usage by category (Percentages based on user generated assets only):
Textures               2.6 mb	 21.4%
…
Total User Assets      6.9 mb	 56.8%
Complete build size    12.1 mb

Used Assets and files from the Resources folder, sorted by uncompressed size:
16.0 mb	 8.6% Built-in Texture2D: sactx-0-4096x4096-ASTC-6x6-UIAtlas-9e1f2c3a
 1.4 mb	 11.5% Assets/Art/Environment/ground_albedo_4k.png
512 b	 0.0% Assets/Data/tiny_flag.bin
```

- **Unity 2022 / Unity 6** write `Complete build size` with no percentage on that line;
  **2019 / 2021** write `Complete size` and may add the percentage. Both are read as the
  complete build total, never as a category.
- Asset rows may start with or without a leading space, use `b` / `bytes` for tiny files,
  and name built-in objects (`Built-in Texture2D: …`), all kept as written.
- The Editor log is shared with other Unity threads, so up to three unrelated lines
  inside the asset list are skipped instead of ending the list early.

Percentages are shown exactly as Unity printed them — relative to the complete build
size, which is why `Total User Assets` can read 56.8% rather than 100%. When a row has no
percentage it is computed against the complete build size the same way.

## Limits

- The Build Report lists **uncompressed** asset sizes as the editor sees them. A WebGL
  build then compresses them into `.data.gz` / `.br`; the log does not split that blob
  back into assets, so for WebGL the folder total is the honest number and the asset list
  is a good guide to what went in.
- File types inside Unity's serialized `.assets` / `.data` bundles are invisible to
  `--dir`; that mode reports what is on disk, which is exact but coarse.
- One build per folder. Point `--dir` at a single target's output folder, not at the
  parent of several platforms.

## License

MIT — see [LICENSE](LICENSE).
