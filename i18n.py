"""界面语言：中文（默认）/ English。界面文字在代码里写中文，T() 按当前语言换成英文。
英文术语按游戏英文版：Battle Skill / Combo Skill / Ultimate / Operator / Basic Attack / Final Strike / Dive Attack。"""

LANG = "zh"


def set_lang(lang):
    global LANG
    LANG = "en" if lang == "en" else "zh"


def T(text, *args):
    """翻译一段界面文字；args 填进 {0} {1} … 占位符。"""
    if LANG == "en":
        text = EN.get(text, text)
    return text.format(*args) if args else text


EN = {
    "从 fz.wiki 导入干员图标": "Import operator icons from fz.wiki",
    "导入": "Import",
    "读取 fz_operators.json 失败：{0}": "Could not read fz_operators.json: {0}",
    "从 fz.wiki 导入": "Import from fz.wiki",
    "将下载 {0} 名干员的头像和技能图标（来源：fz.wiki），并加入干员库。\n已有的同名干员只补空着的图片，你上传过的不会被覆盖。\n\n继续？": "This downloads avatars and skill icons of {0} operators (source: fz.wiki) and adds them to your operators.\nOperators you already have only get their empty images filled; images you uploaded are kept.\n\nContinue?",
    "下载中 {0}/{1}…": "Downloading {0}/{1}…",
    "新增干员 {0} 名，补全图片 {1} 名。干员库已保存。": "Added {0} operators, filled images for {1}. Operators saved.",
    "\n有 {0} 张图片下载失败（网络问题），可以稍后再点一次导入补上。": "\n{0} images failed to download (network problem). Click import again later to fill them in.",
    "导入完成": "Import done",
    "要把你上传的轻击 / 重击 / 跳跃攻击图标换成 wiki 的图标吗？\n（轻击 = 洛茜普通攻击，重击 = 小刻普通攻击，跳跃攻击 = 大潘终结技）": "Replace your uploaded Basic Attack / Final Strike / Dive Attack icons with the wiki icons?\n(Basic Attack = Rossi's Basic Attack, Final Strike = Kay's Basic Attack, Dive Attack = Da Pan's Ultimate)",
    "还没有干员，点左下「新增干员」或「从 fz.wiki 导入」开始。": "No operators yet. Click \"Add operator\" or \"Import from fz.wiki\" at the bottom left to start.",
    "侧键1": "Mouse 4",
    "侧键2": "Mouse 5",
    "中键": "Middle Click",
    "战技":
        "Battle Skill",
    "连携技":
        "Combo Skill",
    "终结技":
        "Ultimate",
    "轻击":
        "Basic Attack",
    "重击":
        "Final Strike",
    "跳跃攻击":
        "Dive Attack",
    "开始技能轴":
        "Start rotation",
    "重新开始":
        "Restart",
    "暂停 / 继续":
        "Pause / Resume",
    "后退一步":
        "Back one step",
    "长按{0}":
        "Hold {0}",
    "{0}号位":
        "Slot {0}",
    "未命名":
        "Untitled",
    "默认轴":
        "Default rotation",
    "更新包损坏":
        "The update package is damaged",
    "更新包里没有程序文件":
        "The update package contains no program files",
    "终末地技能轴":
        "Endfield Skill Bar",
    "切换技能轴":
        "Switch rotation",
    "编辑技能轴 / 干员库…":
        "Edit rotations / operators…",
    "按键绑定…":
        "Key bindings…",
    "外观（透明度）…":
        "Appearance (opacity)…",
    "自动拉伸并居中":
        "Stretch to screen & center",
    "新手教程…":
        "Tutorial…",
    "检查更新…（当前 v{0}）":
        "Check for updates… (current v{0})",
    "暂停/继续":
        "Pause/Resume",
    "以管理员身份重启":
        "Restart as administrator",
    "退出":
        "Exit",
    "缺少依赖":
        "Missing dependency",
    "请先运行：pip install keyboard":
        "Please run first: pip install keyboard",
    "未以管理员运行：游戏窗口里可能收不到按键，点上方「管理员重启」":
        "Not running as administrator: key presses may not reach the bar while the game is focused. Click “Restart as admin” above",
    "按 {0} 开始":
        "Press {0} to start",
    "点「开始」开始":
        "Click “Start” to begin",
    "（{0}号位）":
        " (slot {0})",
    "{0}   第{1}轮   按错了：{2}":
        "{0}   Round {1}   Wrong key: {2}",
    "{0}   第{1}轮   收到：{2}":
        "{0}   Round {1}   Received: {2}",
    "{0}   第{1}轮":
        "{0}   Round {1}",
    "{0}：点上方「编辑」开始排轴":
        "{0}: click “Edit” above to build a rotation",
    "未以管理员":
        "Not running as administrator",
    "切换轴 ▾":
        "Rotation ▾",
    "编辑":
        "Edit",
    "按键":
        "Keys",
    "外观":
        "Appearance",
    "教程":
        "Tutorial",
    "后退":
        "Back",
    "开始":
        "Start",
    "暂停":
        "Pause",
    "管理员重启":
        "Restart as admin",
    "已锁定（点此解锁）":
        "Locked (click to unlock)",
    "锁定":
        "Lock",
    "检查更新":
        "Check for updates",
    "连接 GitHub 失败，请稍后再试。\n\n{0}":
        "Could not reach GitHub. Please try again later.\n\n{0}",
    "还没有配置更新地址。":
        "No update source is configured.",
    "已经是最新版本（v{0}）。":
        "You already have the latest version (v{0}).",
    "更新完成":
        "Update complete",
    "更新完成，请手动重新打开程序。\n({0})":
        "Update complete. Please reopen the app.\n({0})",
    "背景透明度":
        "Background opacity",
    "0 = 背景完全透明，只剩图标和文字":
        "0 = fully transparent background, only icons and text remain",
    "图标和文字透明度":
        "Icon and text opacity",
    "100 = 完全不透明，最清楚":
        "100 = fully opaque, clearest",
    "后面技能淡出程度":
        "Fade of upcoming skills",
    "0 = 后面的技能和当前一样清楚":
        "0 = upcoming skills are as clear as the current one",
    "保存":
        "Save",
    "取消":
        "Cancel",
    "按键绑定":
        "Key bindings",
    "{0} 号位  战技 / 终结技":
        "Slot {0}  Battle Skill / Ultimate",
    "连携技（所有干员）":
        "Combo Skill (all operators)",
    "技能键":
        "Skill keys",
    "控制键":
        "Control keys",
    "请按键…（Esc 取消）":
        "Press a key… (Esc to cancel)",
    "恢复默认":
        "Restore defaults",
    "“{0}”已经绑定给别的功能了，换一个键。":
        "“{0}” is already bound to another action. Pick a different key.",
    "终末地排轴工具":
        "Endfield Rotation Tool",
    "技能轴":
        "Rotations",
    "干员库":
        "Operators",
    "保存并使用当前技能轴":
        "Save and use this rotation",
    "空":
        "Empty",
    "技能轴：":
        "Rotation:",
    "新建":
        "New",
    "复制":
        "Copy",
    "重命名":
        "Rename",
    "删除":
        "Delete",
    "// 队伍与技能":
        "// Team & skills",
    "点头像换干员；点技能加入技能轴（插在选中的技能后面，没选中就加到末尾）":
        "Click an avatar to change the operator; click a skill to add it to the rotation (inserted after the selected step, or at the end if nothing is selected)",
    "攻击提示（不检测按键）  次数：":
        "Attack hints (keys not detected)  Count:",
    "添加{0}":
        "Add {0}",
    "// 技能轴":
        "// Rotation",
    "拖动图标调整顺序 · 双击图标添加/修改备注 · Shift+点击选一段后点「分组」 · 滚轮左右滚动 · Delete 删除选中":
        "Drag icons to reorder · Double-click an icon to add/edit a note · Shift+click a range, then “Group” · Mouse wheel scrolls · Delete removes the selection",
    "← 左移":
        "← Left",
    "右移 →":
        "Right →",
    "备注标签":
        "Note",
    "改攻击次数":
        "Attack count",
    "分组 / 组标签":
        "Group / label",
    "取消分组":
        "Ungroup",
    "清空":
        "Clear",
    "{0}号位\n[{1}]":
        "Slot {0}\n[{1}]",
    "点我选干员":
        "Pick operator",
    "形态二·":
        "Form 2 · ",
    "形态一·":
        "Form 1 · ",
    "，已选第 {0}~{1} 步":
        ", steps {0}~{1} selected",
    "，已选第 {0} 步":
        ", step {0} selected",
    "共 {0} 步":
        "{0} steps",
    "选择 {0} 号位干员":
        "Choose operator for slot {0}",
    "空位":
        "Empty slot",
    "干员库还是空的，先到「干员库」页添加干员。":
        "The operator library is empty. Add operators on the “Operators” tab first.",
    "技能轴名称：":
        "Rotation name:",
    "新建技能轴":
        "New rotation",
    "复制技能轴":
        "Copy rotation",
    " 副本":
        " copy",
    "重命名技能轴":
        "Rename rotation",
    "至少要保留一个技能轴":
        "At least one rotation must remain",
    "确定删除技能轴「{0}」？":
        "Delete rotation “{0}”?",
    "确定清空这个技能轴的所有步骤？":
        "Clear all steps of this rotation?",
    "先在技能轴里点选一个技能":
        "Select a step in the rotation first",
    "备注（显示在悬浮栏上，留空删除）：":
        "Note (shown on the overlay; leave empty to remove):",
    "分组":
        "Group",
    "先点选第一个技能，再按住 Shift 点最后一个技能，选中一段。":
        "Click the first step, then Shift+click the last step to select a range.",
    "分组标签":
        "Group label",
    "第 {0}~{1} 步的组标签（显示在悬浮栏上）：":
        "Group label for steps {0}~{1} (shown on the overlay):",
    "先在技能轴里点选一个轻击/重击/跳跃攻击步骤，\n再在“次数”框里填好次数":
        "Select a Basic Attack / Final Strike / Dive Attack step first,\nthen enter the number in the “Count” box",
    "干员列表":
        "Operator list",
    "（双形态）":
        " (dual form)",
    "新增干员":
        "Add operator",
    "保存干员库":
        "Save operators",
    "// 攻击图标（所有干员通用）":
        "// Attack icons (shared by all operators)",
    "上传{0}":
        "Upload {0}",
    "// 干员资料":
        "// Operator details",
    "还没有干员，点左下「新增干员」开始。":
        "No operators yet. Click “Add operator” at the bottom left to begin.",
    "名字：":
        "Name:",
    "双形态（有两套技能组）":
        "Dual form (two skill sets)",
    "上传头像":
        "Upload avatar",
    "形态一技能":
        "Form 1 skills",
    "技能":
        "Skills",
    "形态二技能":
        "Form 2 skills",
    "已保存（{0}）":
        "Saved ({0})",
    "干员名字：":
        "Operator name:",
    "确定删除干员「{0}」？":
        "Delete operator “{0}”?",
    "\n以下技能轴里的这个位置会变成空位：":
        "\nThis slot will become empty in the following rotations: ",
    "、":
        ", ",
    "删除干员":
        "Delete operator",
    "选择图片":
        "Choose image",
    "图片":
        "Images",
    "发现新版本":
        "New version available",
    "更新内容":
        "What's new",
    "（这个版本没有写更新说明）":
        "(No release notes for this version)",
    "只会替换程序文件，你的技能轴、干员库和图片（data 文件夹）不会被改动。":
        "Only program files are replaced. Your rotations, operators and images (the data folder) are not touched.",
    "  更新包 {0:.1f} MB":
        "  Package {0:.1f} MB",
    "跳过这个版本":
        "Skip this version",
    "立即更新":
        "Update now",
    "以后再说":
        "Later",
    "正在下载…":
        "Downloading…",
    "正在安装…":
        "Installing…",
    "更新失败":
        "Update failed",
    "{0}\n\n可以稍后再试，或者去 GitHub 页面手动下载：\n{1}":
        "{0}\n\nTry again later, or download it manually from the GitHub page:\n{1}",
    "更新完成，正在重启…":
        "Update complete, restarting…",
    "正在下载… {0:.1f} MB":
        "Downloading… {0:.1f} MB",
    "新手教程":
        "Tutorial",
    "跳过教程":
        "Skip tutorial",
    "下一步":
        "Next",
    "上一步":
        "Back",
    "未设置":
        "Not set",
    "欢迎使用终末地排轴工具":
        "Welcome to the Endfield Rotation Tool",
    "这是一个悬浮在游戏上方的技能轴提示条：你事先排好一套技能顺序，打游戏时它会告诉你下一个该放什么，你按对了键就自动跳到下一个。\n\n程序只监听键盘和鼠标按键，不读取、不修改游戏。\n\n接下来大约 3 分钟，带你从添加干员到实际用起来走一遍。可以随时点「跳过教程」，之后在右键菜单或工具栏「教程」里重新打开。":
        "This is a skill rotation bar that floats above the game. Plan a skill order in advance, and while you play it tells you what to cast next. Press the right key and it moves on to the next step.\n\nThe app only listens to keyboard and mouse buttons. It does not read or modify the game.\n\nThe next 3 minutes walk you from adding operators to actually using it. You can click “Skip tutorial” at any time and reopen it later from the right-click menu or the “Tutorial” button.",
    "悬浮条和工具栏":
        "The overlay and toolbar",
    "黄框里就是悬浮条。最上面一排是工具栏：\n· 按住悬浮条空白处拖动可以移动位置\n· 拖右下角的斜线可以改大小（高度决定图标大小，宽度决定能看到几个技能）\n· 按住 Ctrl 滚动鼠标滚轮可以整体缩放\n· 「自动拉伸并居中」：一键铺满当前屏幕宽度并居中\n· 右键悬浮条也能打开同样的菜单":
        "The yellow frame shows the overlay. The top row is the toolbar:\n· Drag an empty part of the overlay to move it\n· Drag the lines in the bottom-right corner to resize (height sets the icon size, width sets how many skills you see)\n· Hold Ctrl and scroll the mouse wheel to zoom everything\n· “Stretch to screen & center” fills the current screen width and centers the bar\n· Right-clicking the overlay opens the same menu",
    "第一步：打开排轴工具":
        "Step 1: open the rotation editor",
    "所有的排轴都在「排轴工具」窗口里完成。":
        "All rotation building happens in the “Rotation Tool” window.",
    "点一下工具栏上的「编辑」":
        "Click “Edit” on the toolbar",
    "干员库：先准备干员":
        "Operators: prepare your operators first",
    "排轴前要先有干员。切到「干员库」页：\n· 「新增干员」：添加一个干员，名字自己填\n· 「删除」：删掉左边列表里选中的干员\n· 左边列表里点一个干员，就能在右边改他的资料":
        "You need operators before building a rotation. Switch to the “Operators” tab:\n· “Add operator” adds an operator; type the name yourself\n· “Delete” removes the operator selected in the list\n· Click an operator in the list on the left to edit its details on the right",
    "干员资料：头像和技能图":
        "Operator details: avatar and skill icons",
    "右边是选中干员的资料：\n· 点头像格可以上传头像图片\n· 战技、连携技、终结技各点一下上传对应的技能图标\n· 勾上「双形态」可以再给第二种形态配一套技能（同样的按键）\n图片支持 png / jpg，透明背景也可以。":
        "The right side shows the selected operator:\n· Click the avatar box to upload an avatar image\n· Click Battle Skill, Combo Skill and Ultimate to upload each skill icon\n· Tick “Dual form” to give a second form its own skill set (same keys)\nPNG and JPG are supported, transparent backgrounds too.",
    "记得保存干员库":
        "Remember to save the operators",
    "改完干员资料后点「保存干员库」，干员库就单独保存好了，不用等排完轴再保存，以后所有技能轴都能用这些干员。":
        "After editing operators, click “Save operators”. The operator library is saved on its own, so you don't have to finish a rotation first, and every rotation can use these operators.",
    "组队：选 4 个干员":
        "Team: pick 4 operators",
    "回到「技能轴」页。左边 4 行是队伍的 1~4 号位，顺序要和游戏里的队伍顺序一致。\n· 点某一行的头像，从弹出的列表里选干员\n· 按键规则：战技 = 点按该号位的键（{0}）；终结技 = 长按同一个键，或 Alt+该键；连携技 = {1}（所有干员一样）":
        "Back on the “Rotations” tab, the 4 rows on the left are slots 1~4 of your team. Keep the same order as your in-game team.\n· Click a row's avatar and pick an operator from the list\n· Key rules: Battle Skill = tap that slot's key ({0}); Ultimate = hold the same key, or Alt + that key; Combo Skill = {1} (same for every operator)",
    "把技能加进技能轴":
        "Add skills to the rotation",
    "每行头像右边是这个干员的战技、连携技、终结技图标。点一下，这个技能就加到下面的技能轴里：\n· 技能轴里选中了某个技能时，新技能插在它后面\n· 没选中时加到最后\n按游戏里的出手顺序依次点就行。":
        "Next to each avatar are that operator's Battle Skill, Combo Skill and Ultimate icons. Click one to add it to the rotation below:\n· If a step is selected in the rotation, the new skill goes right after it\n· Otherwise it goes at the end\nJust click them in the order you cast them in game.",
    "攻击提示（轻击 / 重击 / 跳跃攻击）":
        "Attack hints (Basic Attack / Final Strike / Dive Attack)",
    "这一排可以往技能轴里插入「攻击提示」，比如“先普攻 3 下再放战技”。\n先在「次数」里填好次数，再点要加的攻击。\n攻击提示只是提醒，不检测按键：你按下后面那个技能的键时，会自动跳过它。":
        "This row inserts “attack hints” into the rotation, e.g. “3 basic attacks, then a Battle Skill”.\nEnter the count in “Count” first, then click the attack to add.\nAttack hints are reminders only and keys are not detected: when you press the key of the next skill, the hint is skipped automatically.",
    "技能轴：调整顺序、备注、分组":
        "Rotation: reorder, notes, groups",
    "下面这条就是排好的技能轴，从左往右依次释放：\n· 拖动图标调整顺序；滚轮左右滚动\n· 双击一个技能可以加「备注」，比如“等破防”，会以黄色标签显示在悬浮条上\n· 点第一个技能，再按住 Shift 点最后一个，选中一段后点「分组 / 组标签」，悬浮条上会用括线把这一段框起来\n· 选中后按 Delete 删除":
        "This strip is your rotation, cast from left to right:\n· Drag icons to reorder; the mouse wheel scrolls\n· Double-click a step to add a note such as “wait for break”; it shows as a yellow tag on the overlay\n· Click the first step, Shift+click the last one, then click “Group / label” to bracket that range on the overlay\n· Press Delete to remove the selection",
    "多套技能轴":
        "Multiple rotations",
    "可以排好几套轴（比如不同队伍、不同 Boss）。这一排可以新建、复制、改名、删除。\n打游戏时在悬浮条的「切换轴」里切换。":
        "You can keep several rotations (e.g. for different teams or bosses). This row creates, copies, renames and deletes them.\nIn game, switch with “Rotation” on the overlay.",
    "保存并使用":
        "Save and use",
    "排好后点「保存并使用当前技能轴」，窗口会关闭，悬浮条马上换成这套轴。\n点「取消」则放弃这次所有改动。":
        "When you're done, click “Save and use this rotation”. The window closes and the overlay switches to this rotation right away.\n“Cancel” discards all changes made this time.",
    "点「保存并使用当前技能轴」（直接点下一步也会帮你保存）":
        "Click “Save and use this rotation” (clicking Next also saves for you)",
    "工具栏「按键」里可以改所有按键：\n· 4 个号位的技能键、连携技键（可以绑鼠标侧键、中键）\n· 开始 {0}、重新开始 {1}、暂停 {2}、后退一步 {3}\n点按钮后按下想要的键即可，Esc 取消。":
        "“Keys” on the toolbar lets you change every key:\n· The skill keys of the 4 slots and the Combo Skill key (mouse side buttons and middle button work too)\n· Start {0}, Restart {1}, Pause {2}, Back one step {3}\nClick a button, then press the key you want. Esc cancels.",
    "工具栏「外观」里有三个滑条：\n· 背景透明度：0 = 只剩图标和文字\n· 图标和文字透明度\n· 后面技能的淡出程度\n拖动时悬浮条会实时变化。":
        "“Appearance” on the toolbar has three sliders:\n· Background opacity: 0 leaves only icons and text\n· Icon and text opacity\n· How much upcoming skills fade\nThe overlay updates live while you drag.",
    "怎么看悬浮条":
        "Reading the overlay",
    "· 黄框框住的是现在该放的技能，它总在中间；放完的技能往左滑走并淡出\n· 上面一行是战技 / 终结技 / 攻击提示，下面一行是连携技\n· 技能下面的小牌子是要按的键；当前技能的牌子是黄色\n· 按对了：黄色菱形扩散；放出终结技：黄色光条扫过；按错了：框变红并抖动，状态栏显示“按错了”\n· 长按终结技时，框外会有一圈蓄力进度":
        "· The skill in the yellow frame is the one to cast now, always in the center; cast skills slide left and fade\n· The top row shows Battle Skills / Ultimates / attack hints, the bottom row shows Combo Skills\n· The small tag under each skill is the key to press; the current skill's tag is yellow\n· Correct key: a yellow diamond bursts; Ultimate cast: a yellow light sweeps across; wrong key: the frame turns red and shakes and the status bar says “Wrong key”\n· While you hold an Ultimate, a charge ring fills around the frame",
    "试一试：开始技能轴":
        "Try it: start the rotation",
    "程序打开时是暂停的。按 {0} 开始；{1} 回到第一个技能重新开始；{2} 暂停 / 继续；{3} 后退一步。\n\n这些键在游戏里也能用，不用切出游戏。":
        "The app starts paused. Press {0} to start; {1} goes back to the first skill and restarts; {2} pauses / resumes; {3} goes back one step.\n\nThese keys work in game too, no need to tab out.",
    "现在按 {0}，再按一下黄框技能对应的键":
        "Now press {0}, then press the key of the skill in the yellow frame",
    "锁定悬浮条":
        "Lock the overlay",
    "调整好位置后点右上角「锁定」：工具栏会隐藏，悬浮条不能再被拖动或误点，但技能按键和开始 / 暂停等键照常有效。再点一次就解锁。":
        "Once it's positioned, click “Lock” at the top right: the toolbar hides and the overlay can no longer be dragged or clicked by accident, but skill keys and Start / Pause still work. Click it again to unlock.",
    "完成！":
        "All done!",
    "最后一点：如果游戏是以管理员身份运行的，本程序也要以管理员运行才能收到按键（程序默认会自动请求管理员权限；没有的话状态栏会提示，点「管理员重启」即可）。\n\n想再看一遍教程：右键悬浮条 →「新手教程」，或工具栏「教程」。祝你排轴顺利！":
        "One last thing: if the game runs as administrator, this app must too in order to receive key presses (it asks for administrator rights automatically; if it doesn't have them, the status bar tells you, just click “Restart as admin”).\n\nTo see this tutorial again: right-click the overlay → “Tutorial”, or the “Tutorial” button on the toolbar. Happy rotating!",
    "完成":
        "Finish",
    "✓ 完成":
        "✓ Done",
    "试试看":
        "Try it",
}
