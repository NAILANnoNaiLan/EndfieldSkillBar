# 终末地排轴工具（技能轴悬浮条）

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
