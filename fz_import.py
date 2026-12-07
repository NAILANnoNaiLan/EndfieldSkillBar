"""从 fz.wiki 导入干员头像和技能图标。

fz_operators.json 记录了每个干员的图片地址（从 https://www.fz.wiki/wiki/干员 整理）。
导入时把图片下载到 data/assets，再合并进干员库：
  - 干员库里没有的干员：新增，头像和技能图全部填好（双形态干员自动勾选并填第二套）
  - 已有的同名干员：只补空着的图片，你自己上传过的不会被覆盖
"""
import hashlib
import json
import os
import urllib.request

import rotation as rot

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) EndfieldSkillBar"


def data_file():
    return os.path.join(rot.app_dir(), "fz_operators.json")


def load_data(path=None):
    with open(path or data_file(), encoding="utf-8") as f:
        return json.load(f)


def asset_name(path):
    ext = os.path.splitext(path)[1].lower() or ".png"
    return "assets/fz_" + hashlib.sha1(path.encode()).hexdigest()[:16] + ext


def all_paths(data):
    out = []
    for o in data["operators"]:
        out.append(o["avatar"])
        out += list(o["skills"].values())
        out += list(o.get("skills2", {}).values())
    out += list(data.get("attack_icons", {}).values())  # 轻击/重击/下落攻击图标
    for layers in data.get("frame_styles", {}).values():  # 技能图标的背景圆盘和属性色遮罩
        out += [l[1] for l in layers if l[0] in ("img", "mask")]
    return [p for i, p in enumerate(out) if p and p not in out[:i]]


def download_all(data, data_dir, progress=None, fetch=None):
    """下载所有图片（已下载过的跳过）。返回 {原地址: 相对路径}，失败的不在其中。"""
    fetch = fetch or _fetch
    paths = all_paths(data)
    done, failed = {}, []
    for k, p in enumerate(paths, 1):
        rel = asset_name(p)
        dest = os.path.join(data_dir, rel)
        if not os.path.exists(dest):
            try:
                blob = fetch(data["base"] + p)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest + ".part", "wb") as f:
                    f.write(blob)
                os.replace(dest + ".part", dest)
            except Exception as e:  # 网络问题等：跳过这一张
                failed.append((p, str(e)))
                if progress:
                    progress(k, len(paths))
                continue
        done[p] = rel
        if progress:
            progress(k, len(paths))
    compose_all(data, data_dir, done)
    return done, failed


def composed_name(path):
    return "assets/fzc_" + hashlib.sha1(path.encode()).hexdigest()[:16] + ".png"


def _rgb(css):
    nums = [int(float(x)) for x in css[css.index("(") + 1:css.index(")")].split(",")[:3]]
    return tuple(nums)


def compose(layers, glyph_file, files_abs, size=256):
    """按 fz.wiki 的叠法合成技能图标：背景圆盘 + 属性色遮罩 + 技能图案。"""
    from PIL import Image
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    def place(img, box):
        l, t, w, h = box
        w_px, h_px = max(1, round(size * w / 100)), max(1, round(size * h / 100))
        img = img.convert("RGBA").resize((w_px, h_px), Image.LANCZOS)
        layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        layer.paste(img, (round(size * l / 100), round(size * t / 100)))
        out.alpha_composite(layer)

    for layer in layers:
        kind = layer[0]
        if kind == "img":
            place(Image.open(files_abs[layer[1]]), layer[2])
        elif kind == "mask":
            mask = Image.open(files_abs[layer[1]]).convert("RGBA")
            color = Image.new("RGBA", mask.size, _rgb(layer[2]) + (255,))
            color.putalpha(mask.getchannel("A"))
            place(color, layer[3])
        elif kind == "glyph":
            place(Image.open(glyph_file), layer[1])
    return out


def compose_all(data, data_dir, files):
    """把下载好的技能图案合成为带背景的图标，files 里的技能图换成合成后的图。"""
    styles, glyph_style = data.get("frame_styles", {}), data.get("glyph_style", {})
    if not styles:
        return
    abs_ = {p: os.path.join(data_dir, rel) for p, rel in files.items()}
    for glyph, sid in glyph_style.items():
        layers = styles.get(sid)
        if glyph not in files or not layers:
            continue
        needed = [l[1] for l in layers if l[0] in ("img", "mask")]
        if any(n not in abs_ for n in needed):
            continue
        rel = composed_name(glyph)
        dest = os.path.join(data_dir, rel)
        try:
            if not os.path.exists(dest):
                compose(layers, abs_[glyph], abs_).save(dest + ".part.png")
                os.replace(dest + ".part.png", dest)
            files[glyph] = rel
        except Exception:
            pass  # 合成失败就用原图


def _fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.fz.wiki/"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def is_fz_asset(rel):
    return bool(rel) and os.path.basename(rel).startswith(("fz_", "fzc_"))


def user_attack_icons(cfg, data):
    """你自己上传过、会被 wiki 攻击图标替换掉的攻击类型。"""
    icons = cfg.get("attack_icons", {})
    return [t for t in data.get("attack_icons", {}) if icons.get(t) and not is_fz_asset(icons[t])]


def merge(cfg, data, files, replace_attack=False):
    """把下载好的图片合并进 cfg 的干员库。返回 (新增的干员名, 补图的干员名)。

    攻击图标：空着的或之前从 wiki 导入的直接换成 wiki 的；你上传过的只有 replace_attack=True 才替换。"""
    icons = cfg.setdefault("attack_icons", {})
    for t, path in data.get("attack_icons", {}).items():
        if path in files and (not icons.get(t) or is_fz_asset(icons[t]) or replace_attack):
            icons[t] = files[path]
    aliases = data.get("aliases", {})
    by_name = {o["name"]: o for o in cfg["operators"]}
    added, filled = [], []
    for src in data["operators"]:
        names = [src["name"]] + aliases.get(src["name"], [])
        op = next((by_name[n] for n in names if n in by_name), None)
        new = op is None
        if new:
            op = rot.blank_operator(rot.new_operator_id(cfg), src["name"])
            cfg["operators"].append(op)
            by_name[op["name"]] = op
        changed = False

        def put(holder, key, path):
            nonlocal changed
            # 空着的补上；之前导入的不带背景的旧图标升级成带背景的（你自己上传的不动）
            if path in files and (not holder.get(key) or holder.get(key) == asset_name(path)) \
                    and holder.get(key) != files[path]:
                holder[key] = files[path]
                changed = True

        put(op, "avatar", src["avatar"])
        for t, p in src["skills"].items():
            put(op["skills"], t, p)
        if src.get("skills2"):
            if new:
                op["dual"] = True
            for t, p in src["skills2"].items():
                put(op["skills2"], t, p)
        if new:
            added.append(op["name"])
        elif changed:
            filled.append(op["name"])
    return added, filled
