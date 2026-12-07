"""技能轴核心逻辑：按键识别 + 技能轴推进。不依赖界面，可单独测试。

游戏按键规则（来自用户说明）：
  - 战技：按队伍编入顺序，1/2/3/4 短按
  - 终结技：长按对应的 1/2/3/4 键 0.3 秒
  - 连携技：满足条件后按 E（不区分角色）
  - 轻击 / 重击 / 跳跃攻击：只作提示，不检测按键；按下后面技能的键时自动跳过
"""
import json
import os
import sys

from i18n import T

SKILL_TYPES = ("battle", "combo", "ultimate")
class _Names(dict):
    """名字表：取值时按当前界面语言翻译。"""

    def __getitem__(self, k):
        return T(dict.__getitem__(self, k))


SKILL_NAMES = _Names({"battle": "战技", "combo": "连携技", "ultimate": "终结技"})
SLOT_KEYS = ("1", "2", "3", "4")
COMBO_KEY = "e"
ATTACK_TYPES = ("light", "heavy", "jump")
ATTACK_SHORT_EN = {"light": "ATK", "heavy": "Final", "jump": "Dive"}  # 英文界面里图标下面放不下全名
ATTACK_NAMES = _Names({"light": "轻击", "heavy": "重击", "jump": "跳跃攻击"})
MAX_ATTACK_COUNT = 30


def is_attack(step):
    return step["type"] in ATTACK_TYPES


def app_dir():
    """程序所在目录（打包成 exe 后为 exe 所在目录）。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DEFAULT_KEYBINDS = {
    # 扫描码（按物理位置识别，不受输入法影响）+ 显示名
    "slots": [{"scan": 2, "name": "1"}, {"scan": 3, "name": "2"}, {"scan": 4, "name": "3"}, {"scan": 5, "name": "4"}],
    "combo": {"scan": 18, "name": "E"},
    # 控制键：开始 / 重新开始 / 暂停继续 / 后退一步
    "start": {"scan": 64, "name": "F6"},
    "restart": {"scan": 66, "name": "F8"},
    "pause": {"scan": 67, "name": "F9"},
    "back": {"scan": 65, "name": "F7"},
}
CONTROL_KEYS = ("start", "restart", "pause", "back")
CONTROL_NAMES = _Names({"start": "开始技能轴", "restart": "重新开始", "pause": "暂停 / 继续", "back": "后退一步"})


def key_label(name):
    """按键名显示用：鼠标侧键/中键的名字按界面语言翻译（配置里存的是中文名）。"""
    return T(name) if name in ("侧键1", "侧键2", "中键") else name


def op_label(name):
    """干员名显示用：英文界面下把官方中文名换成官方英文名（配置里存的仍是用户填的名字）。"""
    import i18n
    return OP_NAMES_EN.get(name, name) if i18n.LANG == "en" else name


OP_NAMES_EN = {
    "管理员": "Endministrator", "管理员·男": "Endministrator (M)", "管理员·女": "Endministrator (F)",
    "余烬": "Ember", "洁尔佩塔": "Gilberta", "黎风": "Lifeng", "莱万汀": "Laevatain", "伊冯": "Yvonne",
    "艾尔黛拉": "Ardelia", "别礼": "Last Rite", "骏卫": "Pogranichnik", "佩丽卡": "Perlica",
    "陈千语": "Chen Qianyu", "狼卫": "Wulfgard", "大潘": "Da Pan", "艾维文娜": "Avywenna", "赛希": "Xaihi",
    "昼雪": "Snowshine", "弧光": "Arclight", "阿列什": "Alesh", "安塔尔": "Antal", "萤石": "Fluorite",
    "埃特拉": "Estella", "卡契尔": "Catcher", "秋栗": "Akekuri", "洛茜": "Rossi", "汤汤": "Tangtang",
    "庄方宜": "Zhuang Fangyi", "卡缪": "Camille", "弭弗": "Mi Fu", "梨诺": "Liino", "诀": "Arcane",
    "决": "Arcane", "噗切娜": "Purrchena", "提弗洛斯": "Typhoeus", "明河": "Argent Flow", "祀": "Si",
    "小刻": "Kay", "米米诺": "Mimino",
}


def key_hint(step, keybinds=None):
    """某一步在游戏里该怎么按；轻击/重击显示次数，如“轻击×3”。"""
    if is_attack(step):
        import i18n
        name = ATTACK_SHORT_EN[step["type"]] if i18n.LANG == "en" else ATTACK_NAMES[step["type"]]
        return f"{name}×{step.get('count', 1)}"
    kb = keybinds or DEFAULT_KEYBINDS
    if step["type"] == "combo":
        return key_label(kb["combo"]["name"])
    k = key_label(kb["slots"][step["slot"]]["name"])
    return T("长按{0}", k) if step["type"] == "ultimate" else k


def scan_map(keybinds):
    """扫描码 -> 逻辑键（"1"~"4" 代表 1~4 号位，"e" 代表连携技）。"""
    m = {}
    for i, k in enumerate(keybinds["slots"]):
        m[k["scan"]] = SLOT_KEYS[i]
    m[keybinds["combo"]["scan"]] = COMBO_KEY
    return m


def control_map(keybinds):
    """扫描码 -> 控制动作（start / restart / pause / back）。"""
    return {keybinds[k]["scan"]: k for k in CONTROL_KEYS if k in keybinds}


def skill_image(member, step):
    """某一步要显示的技能图：双形态干员的形态二用第二套技能组。"""
    if step.get("form") == 2 and member.get("dual"):
        return member.get("skills2", {}).get(step["type"], "")
    return member["skills"].get(step["type"], "")


class KeyInterpreter:
    """把原始的按下/松开事件翻译成游戏动作。

    输出动作为 (类型, 位置)：("battle", 0) / ("ultimate", 2) / ("combo", None)
    - 1~4 按住达到 hold_seconds 就立刻判定为终结技（不用等松开）
    - 1~4 在 hold_seconds 之前松开判定为战技
    - E 按下即判定为连携技
    """

    # 按住时系统每隔几十毫秒会重复发“按下”。如果一个键超过这么久没有任何事件又“按下”了，
    # 说明上次的“松开”丢了（游戏卡顿时 Windows 偶尔会丢键盘事件），当成新的一次按键。
    STALE_SECONDS = 1.2

    def __init__(self, hold_seconds=0.3):
        self.hold_seconds = hold_seconds
        self._down = {}  # key -> (按下时间, 是否已判定)
        self._seen = {}  # key -> 最近一次收到该键事件的时间

    def on_down(self, key, t, alt=False):
        """alt=True 表示同时按着 Alt：Alt+数字键 直接判定为终结技。"""
        key = key.lower()
        if key in self._down:
            last = self._seen.get(key, self._down[key][0])
            self._seen[key] = t
            if t - last < self.STALE_SECONDS:  # 按住时的重复按键事件，忽略
                return None
            del self._down[key]  # 上次的松开丢了
        self._seen[key] = t
        if key == COMBO_KEY:
            self._down[key] = (t, True)
            return ("combo", None)
        if key in SLOT_KEYS:
            if alt:
                self._down[key] = (t, True)
                return ("ultimate", SLOT_KEYS.index(key))
            self._down[key] = (t, False)
        return None

    def on_up(self, key, t):
        key = key.lower()
        info = self._down.pop(key, None)
        if info is None or key not in SLOT_KEYS:
            return None
        start, fired = info
        if fired:
            return None
        if t - start >= self.hold_seconds:
            return ("ultimate", SLOT_KEYS.index(key))
        return ("battle", SLOT_KEYS.index(key))

    def poll(self, t):
        """定时调用：按住超过阈值的键立刻判定为终结技。"""
        out = []
        for key, (start, fired) in list(self._down.items()):
            if not fired and key in SLOT_KEYS and t - start >= self.hold_seconds:
                self._down[key] = (start, True)
                out.append(("ultimate", SLOT_KEYS.index(key)))
        return out

    def clear(self):
        self._down.clear()
        self._seen.clear()


class Rotation:
    """技能轴：steps 为 [{"slot": 0~3, "type": "battle|combo|ultimate"}, ...]"""

    def __init__(self, steps, loop=True):
        self.steps = list(steps)
        self.loop = loop
        self.index = 0
        self.cycle = 1

    @property
    def current(self):
        if 0 <= self.index < len(self.steps):
            return self.steps[self.index]
        return None

    def window(self, n):
        """从当前步开始的 n 步（循环模式下接到下一轮开头）。"""
        out = []
        if not self.steps:
            return out
        i = self.index
        while len(out) < n:
            if i >= len(self.steps):
                if not self.loop:
                    break
                i = 0
            out.append(self.steps[i])
            i += 1
        return out

    @staticmethod
    def matches(step, action):
        kind, slot = action
        if is_attack(step) or step["type"] != kind:
            return False
        return kind == "combo" or step["slot"] == slot

    def apply(self, action):
        """动作与当前该放的技能一致则推进并返回 True，否则忽略。

        当前若是轻击/重击提示，就看它后面第一个技能：按对了那个技能，
        会连同前面的攻击提示一起跳过。
        """
        n = len(self.steps)
        i = self.index
        if i >= n:
            return False
        wrapped = 0
        for _ in range(n):
            if not is_attack(self.steps[i]):
                break
            i += 1
            if i >= n:
                if not self.loop:
                    return False
                i = 0
                wrapped += 1
        if not self.matches(self.steps[i], action):
            return False
        self.index = i + 1
        self.cycle += wrapped
        if self.index >= n and self.loop:
            self.index = 0
            self.cycle += 1
        return True

    def back(self):
        if self.index > 0:
            self.index -= 1
        elif self.loop and self.cycle > 1 and self.steps:
            self.index = len(self.steps) - 1
            self.cycle -= 1

    def reset(self):
        self.index = 0
        self.cycle = 1


DEFAULT_SETTINGS = {
    "x": 200,
    "y": 80,
    "width": 420,           # 悬浮条宽度（像素），拉长可显示更多技能
    "height": 130,          # 悬浮条高度（像素），决定图标和文字大小
    "opacity": 1.0,         # 图标和文字的透明度（1 = 不透明）
    "bg_opacity": 0.75,     # 悬浮栏背景的透明度（0 = 完全透明）
    "fade": 0.6,            # 后面技能的淡出程度（0 = 不淡出，1 = 最后一个几乎看不见）
    "hold_seconds": 0.3,    # 长按多久算终结技
    "loop": True,
    "locked": False,        # 悬浮条是否锁定（锁定后只能点锁定键）
    "tutorial_done": False,  # 新手教程看过 / 跳过了（第一次打开时自动弹出）
    "auto_update": True,    # 启动时检查新版本
    "lang": "",             # 界面语言 zh / en；空 = 第一次启动时让用户选
    "skip_version": "",     # 用户选了「跳过这个版本」的版本号
    "keybinds": DEFAULT_KEYBINDS,
    "hotkeys": {},
}


def blank_operator(op_id, name):
    return {"id": op_id, "name": name, "avatar": "", "dual": False,
            "skills": {t: "" for t in SKILL_TYPES}, "skills2": {t: "" for t in SKILL_TYPES}}


def blank_rotation(name):
    return {"name": name, "team": [None, None, None, None], "steps": []}


def new_operator_id(cfg):
    used = {o["id"] for o in cfg["operators"]}
    n = 1
    while f"op{n}" in used:
        n += 1
    return f"op{n}"


def find_operator(cfg, op_id):
    for o in cfg["operators"]:
        if o["id"] == op_id:
            return o
    return None


def team_member(cfg, rotation, slot):
    """技能轴第 slot 个位置上的干员；没选干员时返回占位干员。"""
    op = find_operator(cfg, rotation["team"][slot]) if rotation["team"][slot] else None
    return op or blank_operator(None, T("{0}号位", slot + 1))


def clean_steps(steps):
    """整理步骤列表；旧版技能上的“重击标签”转换成它前面的一个“重击×1”步骤。"""
    out = []
    for s in steps:
        t = s.get("type")
        if t in ATTACK_TYPES:
            try:
                count = int(s.get("count", 1))
            except (TypeError, ValueError):
                count = 1
            step = {"type": t, "count": max(1, min(MAX_ATTACK_COUNT, count))}
            if str(s.get("note", "")).strip():
                step["note"] = str(s["note"]).strip()[:40]
            out.append(_keep_group(s, step))
            continue
        if t not in SKILL_TYPES or s.get("slot") not in (0, 1, 2, 3):
            continue
        if s.get("heavy"):
            out.append({"type": "heavy", "count": 1})
        step = {"slot": s["slot"], "type": t}
        if s.get("form") == 2:
            step["form"] = 2
        if str(s.get("note", "")).strip():
            step["note"] = str(s["note"]).strip()[:40]
        out.append(_keep_group(s, step))
    return out


def _keep_group(src, dst):
    """技能分组：gid 相同且相邻的步骤是一组，group 是组标签。"""
    try:
        gid = int(src.get("gid", 0))
    except (TypeError, ValueError):
        gid = 0
    if gid > 0:
        dst["gid"] = gid
        dst["group"] = str(src.get("group", "")).strip()[:20]
    return dst


def lane(step):
    """悬浮栏两行：连携技在下行，战技/终结技/攻击提示在上行。"""
    return 1 if step.get("type") == "combo" else 0


def columns(steps):
    """每一步各占一列，严格按顺序从左往右排（上下两行只区分技能类型）。"""
    return list(range(len(steps)))


def groups(steps):
    """连续的同组步骤：[(开始下标, 结束下标, 标签), ...]"""
    out, i, n = [], 0, len(steps)
    while i < n:
        gid = steps[i].get("gid")
        if not gid:
            i += 1
            continue
        j = i
        while j + 1 < n and steps[j + 1].get("gid") == gid:
            j += 1
        out.append((i, j, steps[i].get("group", "")))
        i = j + 1
    return out


def _clean_operator(o, op_id):
    op = blank_operator(op_id, o.get("name") or op_id)
    op["avatar"] = o.get("avatar", "")
    op["dual"] = bool(o.get("dual", False))
    op["skills"].update(o.get("skills", {}))
    op["skills2"].update(o.get("skills2", {}))
    return op


def migrate(user):
    """把任意版本的配置整理成当前格式（旧版的 team/rotation 自动转成干员库 + 一个技能轴）。"""
    cfg = {"settings": json.loads(json.dumps(DEFAULT_SETTINGS)), "operators": [], "rotations": [], "current": 0,
           "attack_icons": {t: "" for t in ATTACK_TYPES}}
    cfg["attack_icons"].update({k: v for k, v in user.get("attack_icons", {}).items() if k in ATTACK_TYPES})
    us = user.get("settings", {})
    cfg["settings"].update({k: v for k, v in us.items() if k in DEFAULT_SETTINGS and k not in ("hotkeys", "keybinds")})
    if "bg_opacity" not in us and "opacity" in us:  # 旧版只有一个整体透明度
        cfg["settings"]["bg_opacity"] = float(us["opacity"])
        cfg["settings"]["opacity"] = float(us["opacity"]) if us["opacity"] > 0.5 else 1.0

    def key(k):
        return {"scan": int(k["scan"]), "name": str(k.get("name") or k["scan"])}
    kb = us.get("keybinds")
    try:
        if kb and len(kb["slots"]) == 4 and all(int(k["scan"]) > 0 for k in kb["slots"]) and int(kb["combo"]["scan"]) > 0:
            new = {"slots": [key(k) for k in kb["slots"]], "combo": key(kb["combo"])}
            for c in CONTROL_KEYS:
                new[c] = key(kb[c]) if c in kb else dict(DEFAULT_KEYBINDS[c])
            cfg["settings"]["keybinds"] = new
    except (KeyError, TypeError, ValueError):
        pass

    if "width" not in us and "icon_size" in us:  # 旧版按图标大小保存
        size = int(us["icon_size"])
        n = int(us.get("visible_count", 4))
        cfg["settings"]["height"] = size + max(40, size // 2)
        cfg["settings"]["width"] = n * size + (n + 1) * max(8, size // 6)

    if "operators" in user:
        for o in user["operators"]:
            if o.get("id"):
                cfg["operators"].append(_clean_operator(o, o["id"]))
        ids = {o["id"] for o in cfg["operators"]}
        for r in user.get("rotations", []):
            rot = blank_rotation(r.get("name") or T("未命名"))
            team = (list(r.get("team", [])) + [None] * 4)[:4]
            rot["team"] = [t if t in ids else None for t in team]
            rot["steps"] = clean_steps(r.get("steps", []))
            cfg["rotations"].append(rot)
        cfg["current"] = int(user.get("current", 0))
    elif "team" in user:  # v1/v2 旧格式
        rot = blank_rotation(T("默认轴"))
        for i, m in enumerate(user["team"][:4]):
            op = _clean_operator(m, f"op{i + 1}")
            cfg["operators"].append(op)
            rot["team"][i] = op["id"]
        rot["steps"] = clean_steps(user.get("rotation", []))
        cfg["rotations"].append(rot)

    if not cfg["rotations"]:
        cfg["rotations"].append(blank_rotation(T("默认轴")))
    if not 0 <= cfg["current"] < len(cfg["rotations"]):
        cfg["current"] = 0
    return cfg


def config_path():
    return os.path.join(app_dir(), "data", "config.json")


def load_config():
    path = config_path()
    user = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
    return migrate(user)


def save_config(cfg):
    path = config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
