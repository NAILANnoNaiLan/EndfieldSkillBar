# 终末地排轴工具（技能轴悬浮条）

[中文](#中文) | [English](#english)

<a id="中文"></a>

你可以自己创建技能轴，通过悬浮窗在游戏内显示，提示你该施放什么技能。
## 下载和使用

1. 到 [Releases](../../releases/latest) 下载 `EndfieldSkillBar.zip`（免安装版，自带 Python 运行环境），解压到任意文件夹。
2. 双击 `EndfieldSkillBar.exe`。第一次打开会自动弹出新手教程。
3. 程序会请求管理员权限。游戏以管理员身份运行，悬浮条也要有管理员权限才能在游戏里收到按键。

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
