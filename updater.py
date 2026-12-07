"""自动更新：从 GitHub Releases 检查新版本、下载更新包、替换程序文件。

只替换程序文件，绝不碰 data 文件夹（配置、上传的图片、从 wiki 下载的图标）。

更新包（Release 附件 EndfieldSkillBar-update.zip）的结构：
    app.py、rotation.py ...   -> 解压到程序所在文件夹（app\\）
    _root/...                 -> 解压到上一层（便携版根目录：启动器 exe、bat），只有便携版才会用到
任何 data/ 下的条目都会被跳过。
"""
import io
import json
import os
import re
import sys
import tempfile
import urllib.request
import zipfile

from i18n import T
from version import REPO, VERSION

ASSET_NAME = "EndfieldSkillBar-update.zip"
UA = "EndfieldSkillBar-updater"


def parse_version(v):
    """'v1.18.0' / '1.18' -> (1, 18, 0)；不认识的返回 None。"""
    m = re.match(r"^\s*[vV]?\.?\s*(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(v or ""))
    if not m:
        return None
    return tuple(int(x or 0) for x in m.groups())


def is_newer(remote, local=VERSION):
    r, l = parse_version(remote), parse_version(local)
    return bool(r and l and r > l)


def _get(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def check_latest(timeout=8):
    """查询最新的正式版。返回 dict(version, notes, url, size, page) 或 None（没配置仓库）。网络错误直接抛出。"""
    if not REPO:
        return None
    data = json.loads(_get(f"https://api.github.com/repos/{REPO}/releases/latest", timeout).decode("utf-8"))
    asset = next((a for a in data.get("assets", []) if a.get("name") == ASSET_NAME), None)
    return {
        "version": (data.get("tag_name") or "").lstrip("vV"),
        "title": data.get("name") or data.get("tag_name") or "",
        "notes": (data.get("body") or "").strip(),
        "url": asset["browser_download_url"] if asset else None,
        "size": asset.get("size", 0) if asset else 0,
        "page": data.get("html_url", ""),
    }


def download(url, progress=None, timeout=20):
    """下载更新包到内存，progress(已下载, 总大小) 用来更新进度条。"""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        total = int(r.headers.get("Content-Length") or 0)
        buf = io.BytesIO()
        while True:
            chunk = r.read(64 * 1024)
            if not chunk:
                break
            buf.write(chunk)
            if progress:
                progress(buf.tell(), total)
    return buf.getvalue()


def _safe_parts(name):
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts) or ":" in parts[0]:
        return None
    return parts


def apply_update(blob, app_dir=None):
    """把更新包解压覆盖到程序文件夹。先全部写成临时文件，确认无误后再一次性替换，中途出错不会留下半新半旧。
    返回替换的文件数。"""
    app_dir = app_dir or os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.dirname(app_dir)
    portable = os.path.isdir(os.path.join(root_dir, "runtime"))
    zf = zipfile.ZipFile(io.BytesIO(blob))
    if zf.testzip() is not None:
        raise ValueError(T("更新包损坏"))
    plan = []
    for info in zf.infolist():
        if info.is_dir():
            continue
        parts = _safe_parts(info.filename)
        if not parts:
            continue
        if parts[0] == "_root":
            if not portable or len(parts) < 2:
                continue
            base, parts = root_dir, parts[1:]
        else:
            base = app_dir
        if parts[0].lower() in ("data", "runtime") or parts[-1] == "config.json":
            continue  # 用户数据和运行环境永远不动
        plan.append((info, os.path.join(base, *parts)))
    if not any(os.path.basename(t) == "app.py" for _, t in plan):
        raise ValueError(T("更新包里没有程序文件"))
    staged = []
    try:
        for info, target in plan:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            tmp = target + ".new"
            with open(tmp, "wb") as f:
                f.write(zf.read(info))
            staged.append((tmp, target))
        for tmp, target in staged:
            if os.path.exists(target):
                old = target + ".old"
                try:
                    if os.path.exists(old):
                        os.remove(old)
                    os.replace(target, old)  # 正在运行的 exe 不能覆盖，但可以改名
                except OSError:
                    pass
            os.replace(tmp, target)
    finally:
        for tmp, _ in staged:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
    return len(staged)


def cleanup_old(app_dir=None):
    """启动时删掉上次更新留下的 .old 文件。"""
    app_dir = app_dir or os.path.dirname(os.path.abspath(__file__))
    for d in (app_dir, os.path.dirname(app_dir)):
        try:
            for n in os.listdir(d):
                if n.endswith(".old"):
                    try:
                        os.remove(os.path.join(d, n))
                    except OSError:
                        pass
        except OSError:
            pass


def restart_command():
    """更新完重启自己用的命令行。"""
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        exe = exe[:-len("python.exe")] + "pythonw.exe"
    if getattr(sys, "frozen", False):
        return [exe] + sys.argv[1:]
    args = [a for a in sys.argv[1:] if a != "--no-admin"]
    return [exe, os.path.abspath(sys.argv[0])] + args + ["--no-admin"]  # 已经是管理员了，别再弹窗
