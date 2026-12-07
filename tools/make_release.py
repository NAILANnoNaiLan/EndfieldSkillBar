"""生成发布用的两个压缩包（放到 GitHub Release 的附件里）：

  EndfieldSkillBar-update.zip  自动更新用：只有程序文件（+ _root/ 下的启动器和 bat）
  EndfieldSkillBar.zip         完整免安装版：再加上 Windows 版 Python 运行环境（runtime\\）

用法：python tools/make_release.py [runtime 文件夹路径]
  runtime 文件夹 = 已经装好 keyboard、pillow 的 Windows 版 Python（python-build-standalone）。
  不给路径就只生成更新包。
"""
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "release_out")
APP_FILES = ["app.py", "rotation.py", "updater.py", "version.py", "i18n.py", "fz_import.py", "fz_operators.json", "mouse_hook.py",
             "app.ico", "app_icon.png"]
PORTABLE = ["Start.bat", "Start_no_admin.bat", "Reset.bat", "CreateDesktopShortcut.bat", "README.txt"]
LAUNCHER = os.path.join(ROOT, "launcher", "EndfieldSkillBar.exe")


def main():
    sys.path.insert(0, ROOT)
    from version import VERSION
    os.makedirs(OUT, exist_ok=True)
    upd = os.path.join(OUT, "EndfieldSkillBar-update.zip")
    with zipfile.ZipFile(upd, "w", zipfile.ZIP_DEFLATED) as z:
        for f in APP_FILES:
            z.write(os.path.join(ROOT, f), f)
        for f in PORTABLE:
            z.write(os.path.join(ROOT, "portable", f), "_root/" + f)
        if os.path.exists(LAUNCHER):
            z.write(LAUNCHER, "_root/EndfieldSkillBar.exe")
    print("update package:", upd)
    if len(sys.argv) > 1:
        runtime = sys.argv[1]
        full = os.path.join(OUT, "EndfieldSkillBar.zip")
        top = "EndfieldSkillBar"
        with zipfile.ZipFile(full, "w", zipfile.ZIP_DEFLATED) as z:
            for f in APP_FILES:
                z.write(os.path.join(ROOT, f), f"{top}/app/{f}")
            for f in PORTABLE:
                z.write(os.path.join(ROOT, "portable", f), f"{top}/{f}")
            if os.path.exists(LAUNCHER):
                z.write(LAUNCHER, f"{top}/EndfieldSkillBar.exe")
            for d, _, files in os.walk(runtime):
                if "__pycache__" in d:
                    continue
                for f in files:
                    p = os.path.join(d, f)
                    z.write(p, f"{top}/runtime/" + os.path.relpath(p, runtime).replace(os.sep, "/"))
        print("full package:", full)
    print("version:", VERSION)


if __name__ == "__main__":
    main()
