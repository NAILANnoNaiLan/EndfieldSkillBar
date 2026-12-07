# 终末地排轴工具（技能轴悬浮条）

[中文](#中文) | [English](#english)

<a id="中文"></a>

《明日方舟：终末地》用的 Windows 桌面悬浮条。你先排好一套技能顺序，打游戏时它会提示下一个该放什么技能，按对了键就自动跳到下一步。

程序只监听键盘和鼠标按键，不读取游戏内存，也不注入游戏。

## 下载和使用

1. 到 [Releases](../../releases/latest) 下载 `EndfieldSkillBar.zip`（免安装版，自带 Python 运行环境），解压到任意文件夹。
2. 双击 `EndfieldSkillBar.exe`。第一次打开会自动弹出新手教程。
3. 程序会请求管理员权限。游戏以管理员身份运行，悬浮条也要有管理员权限才能在游戏里收到按键。

每次启动都会检查新版本，有更新时会弹窗显示更新内容，确认后自动下载并重启。更新只替换程序文件，`app\data` 文件夹（技能轴、干员库、图片）不会被改动。

## 默认按键

| 技能 | 按法 |
|---|---|
| 战技 | 按 1 / 2 / 3 / 4（对应队伍编入顺序） |
| 终结技 | 长按 1 / 2 / 3 / 4，或 Alt + 数字键 |
| 连携技 | E |
| 开始 / 后退 / 重新开始 / 暂停 | F6 / F7 / F8 / F9 |

所有按键都可以在「按键」里修改，鼠标侧键和中键也能绑定。

## 从源码运行

需要 Python 3.10 以上：

```
pip install -r requirements.txt
python app.py
```

运行测试：`python -m unittest test_rotation test_updater`

## 发布新版本

1. 修改 `version.py` 里的 `VERSION`。
2. 运行 `python tools/make_release.py <runtime 文件夹>`，在 `release_out/` 里生成：
   - `EndfieldSkillBar-update.zip`：自动更新用的更新包，只包含程序文件
   - `EndfieldSkillBar.zip`：完整的免安装版
3. 在 GitHub 上新建一个 Release，标签写成 `v版本号`（例如 `v1.18.0`），把更新内容写进说明里，再把上面两个 zip 作为附件上传。

`launcher/` 里是启动器 `EndfieldSkillBar.exe` 的源码，用 mingw-w64 编译：

```
x86_64-w64-mingw32-windres res.rc -O coff -o res.o
x86_64-w64-mingw32-gcc -O2 -municode -mwindows -o EndfieldSkillBar.exe launcher.c res.o -static
```

## 说明

本项目是玩家自制的工具，和游戏官方没有关系。技能图标、头像等图片需要使用者自己准备并上传，仓库里不包含任何游戏素材。

---

<a id="english"></a>

# Endfield Rotation Tool (Skill Bar Overlay)

A Windows desktop overlay for *Arknights: Endfield*. Plan your skill rotation ahead of time, and during combat the overlay shows which skill to cast next. Press the right key and it moves on to the next step by itself.

The tool only listens to keyboard and mouse buttons. It does not read or modify game memory and does not inject anything into the game.

The interface is in Chinese.

## Features

- **Rotation overlay**: the current skill sits in the center with a yellow frame. Skills you have cast slide off to the left and fade. The top row shows battle skills, ultimates and attack hints, and the bottom row shows combo skills.
- **Feedback animations at 60 fps**: one effect for a correct key, a red shaking frame for a wrong key, a charge ring while you hold an ultimate, and a light sweep when the ultimate fires.
- **Rotation editor**: an operator library with your own avatars and skill icons, 4-member teams, attack hints (light / heavy / jump attack), notes, step groups with labels, and multiple rotations you can switch between.
- **Customizable keys**: every key can be rebound, including mouse side buttons and the middle button.
- **Appearance**: background opacity, icon and text opacity, and how much later skills fade can each be adjusted. The overlay can be resized, auto-stretched to the screen width and locked in place.
- **Interactive tutorial**: shows up on first launch and highlights the real buttons step by step.
- **Auto update**: checks GitHub Releases on every launch, shows the changelog, then downloads and restarts. Your `app\data` folder (rotations, operator library, images) is never touched.

## Download and use

1. Download `EndfieldSkillBar.zip` from [Releases](../../releases/latest). It is a portable build that comes with its own Python runtime. Unzip it anywhere.
2. Run `EndfieldSkillBar.exe`. The tutorial opens on first launch.
3. The app asks for administrator rights. The game runs as administrator, so the overlay needs the same rights to receive key presses while the game is focused.
4. Run the game in borderless or windowed mode. In exclusive fullscreen the game covers the overlay.

## Default keys

| Skill | Key |
|---|---|
| Battle skill | 1 / 2 / 3 / 4 (team order) |
| Ultimate | Hold 1 / 2 / 3 / 4, or Alt + number |
| Combo skill | E |
| Start / Back / Restart / Pause | F6 / F7 / F8 / F9 |

## Run from source

Python 3.10 or newer:

```
pip install -r requirements.txt
python app.py
```

Tests: `python -m unittest test_rotation test_updater`

## Releasing a new version

1. Bump `VERSION` in `version.py`.
2. Run `python tools/make_release.py <runtime folder>`. It writes `EndfieldSkillBar-update.zip` (the auto-update package) and `EndfieldSkillBar.zip` (the full portable build) to `release_out/`.
3. Create a GitHub Release tagged `v<version>` (for example `v1.18.0`). Put the changelog in the description and attach both zip files.

## Disclaimer

This is a fan-made tool and is not affiliated with the game's developer or publisher. Skill icons and avatars must be supplied by the user, and this repository contains no game assets.
