"""Fill VKB blank diagrams with Elite Dangerous bindings from a .binds file.

Usage: python fill_diagrams.py [path/to/file.binds]

With no argument, the preset Elite currently has active is read from
StartPreset.4.start (or StartPreset.start) in the game's Bindings folder.
Diagrams and macros come from files saved with VKBDevCfg; see README.md.

A preset bound to a gamepad instead of the sticks has no diagram to fill:
its gamepad, keyboard and mouse binds are written to out/gamepad.md as
Markdown tables.
"""
import argparse
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
BINDINGS_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) \
    / "Frontier Developments" / "Elite Dangerous" / "Options" / "Bindings"
# Line order in StartPreset.4.start, as in the game's Controls menu.
CATEGORIES = ["General", "Ship", "SRV", "On foot"]
DRAWN_CATEGORIES = CATEGORIES[:2]


def binds_files(name, folder):
    """Custom .binds files for preset `name`, newest version first."""
    pat = re.compile(re.escape(name) + r"(?:\.(\d+)\.(\d+))?\.binds", re.IGNORECASE)
    found = []
    for f in folder.iterdir():
        m = pat.fullmatch(f.name)
        if m:
            found.append(((int(m[1] or 0), int(m[2] or 0)), f))
    return [f for _, f in sorted(found, reverse=True)]


def active_binds(folder=BINDINGS_DIR):
    """Resolve the .binds file of the preset Elite has active."""
    for start in ("StartPreset.4.start", "StartPreset.start"):
        if (folder / start).is_file():
            break
    else:
        sys.exit(f"No StartPreset file in {folder}; pass a .binds file instead.")
    names = [l.strip() for l in (folder / start).read_text(encoding="utf-8-sig").splitlines()
             if l.strip()]
    # Only General and Ship are drawn; SRV and On foot are ignored for now.
    names = names[:len(DRAWN_CATEGORIES)]
    files = {n: binds_files(n, folder) for n in dict.fromkeys(names)}
    print(f"Active presets ({start}):")
    for label, n in zip(DRAWN_CATEGORIES, names):
        print(f"  {label:<8} {n}" + ("" if files[n] else "  (built-in, no .binds file)"))
    custom = [n for n in files if files[n]]
    if not custom:
        sys.exit("General and Ship use built-in presets; there is no .binds file to read.")
    # Prefer the Ship preset: it is the one the sticks are mostly for.
    pick = names[-1] if names[-1] in custom else custom[0]
    if len(set(names)) > 1:
        print(f"  General and Ship use different presets; drawing '{pick}'.")
    return files[pick][0]



MCG = "231D0125"   # Gunfighter MCG Ultimate (right, flight stick)
SGF = "231D0127"   # Space Gunfighter L (left, thrusters)
# Short labels for buttons used as Elite modifier keys: "P+ Galaxy map" means
# hold Pinky, then press. Any other modifier falls back to its button number.
MOD_LABELS = {
    (SGF, "Joy_3"): ("P", "Pinky"),
    (MCG, "Joy_23"): ("G", "GATE CONT PB"),
    (MCG, "Joy_22"): ("M", "MASTER MODE PB"),
}
SCALE = 2


def mod_label(mod):
    dev, key = mod
    if mod in MOD_LABELS:
        return MOD_LABELS[mod][0]
    return ("L" if dev == SGF else "R") + key.replace("Joy_", "")

# Friendly names, keyed by .binds element; context decides colour.
NAMES = {
    # ship
    "ForwardKey": "Thrust fwd", "BackwardKey": "Thrust back",
    "SetSpeedMinus100": "Throttle -100%", "SetSpeedMinus75": "Throttle -75%",
    "SetSpeedMinus50": "Throttle -50%", "SetSpeedMinus25": "Throttle -25%",
    "SetSpeedZero": "Throttle 0%", "SetSpeed25": "Throttle 25%",
    "SetSpeed50": "Throttle 50%", "SetSpeed75": "Throttle 75%",
    "SetSpeed100": "Throttle 100%", "ToggleFlightAssist": "Flight assist",
    "SelectHighestThreat": "Highest threat",
    "TargetNextRouteSystem": "Next route system",
    "UseBoostJuice": "Boost", "Supercruise": "Supercruise",
    "Hyperspace": "Hyperspace jump", "SelectTarget": "Target ahead",
    "CycleNextTarget": "Next target", "CyclePreviousTarget": "Prev target",
    "CycleNextHostileTarget": "Next hostile",
    "CyclePreviousHostileTarget": "Prev hostile",
    "TargetWingman0": "Wingman 1", "TargetWingman1": "Wingman 2",
    "TargetWingman2": "Wingman 3", "SelectTargetsTarget": "Target's target",
    "WingNavLock": "Wing nav-lock", "CycleNextSubsystem": "Next subsystem",
    "CyclePreviousSubsystem": "Prev subsystem", "PrimaryFire": "Primary fire",
    "SecondaryFire": "Secondary fire", "CycleFireGroupNext": "Next fire group",
    "DeployHardpointToggle": "Hardpoints", "ToggleButtonUpInput": "Silent running",
    "DeployHeatSink": "Heat sink", "ShipSpotLightToggle": "Ship lights",
    "RadarIncreaseRange": "Radar range +", "RadarDecreaseRange": "Radar range -",
    "IncreaseEnginesPower": "Pips ENG", "IncreaseWeaponsPower": "Pips WEP",
    "IncreaseSystemsPower": "Pips SYS", "ResetPowerDistribution": "Pips reset",
    "ToggleCargoScoop": "Cargo scoop", "LandingGearToggle": "Landing gear",
    "UseShieldCell": "Shield cell", "FireChaffLauncher": "Chaff",
    "TriggerFieldNeutraliser": "Shutdown field neutraliser",
    "NightVisionToggle": "Night vision", "FocusLeftPanel": "Left panel",
    "FocusCommsPanel": "Comms panel", "FocusRadarPanel": "Role panel",
    "FocusRightPanel": "Right panel", "GalaxyMapOpen": "Galaxy map",
    "SystemMapOpen": "System map", "Pause": "Pause menu",
    "PlayerHUDModeToggle": "HUD mode",
    "RollLeftButton": "Roll left", "RollRightButton": "Roll right",
    "HeadLookToggle": "Headlook",
    "HyperSuperCombination": "FSD (supercruise / jump)", "OrbitLinesToggle": "Orbit lines",
    "QuickCommsPanel": "Quick comms", "OpenCodexGoToDiscovery": "Codex",
    "ExplorationFSSEnter": "FSS mode", "MicrophoneMute": "Mute microphone",
    "HMDReset": "Reset HMD",
    # UI / panel navigation
    "UI_Up": "Up", "UI_Down": "Down", "UI_Left": "Left", "UI_Right": "Right",
    "UI_Select": "Select", "UI_Back": "Back",
    "CycleNextPanel": "Next tab", "CyclePreviousPanel": "Prev tab",
    "CycleNextPage": "Next page", "CyclePreviousPage": "Prev page",
    # Fighter orders
    "OrderDefensiveBehaviour": "Defend", "OrderAggressiveBehaviour": "Attack",
    "OrderFocusTarget": "Focus target", "OrderHoldFire": "Hold fire",
}
AXIS_NAMES = {
    "YawAxisRaw": "Yaw", "RollAxisRaw": "Roll", "PitchAxisRaw": "Pitch",
    "LateralThrustRaw": "Lateral thrust", "VerticalThrustRaw": "Vertical thrust",
    "AheadThrust": "Forward thrust",
    "HeadLookPitchAxisRaw": "Headlook pitch", "HeadLookYawAxis": "Headlook yaw",
    "PitchCamera": "cam pitch", "YawCamera": "cam yaw", "RollCamera": "cam roll",
    "CamTranslateXAxis": "cam X", "CamTranslateYAxis": "cam Y",
    "CamTranslateZAxis": "cam Z", "CamZoomAxis": "cam zoom",
    "MoveFreeCamX": "free-cam X", "MoveFreeCamY": "free-cam Y", "MoveFreeCamZ": "free-cam Z",
}

# (prefix, colour) per context; order = display order inside a field.
# Plain binds come first, then modifier combos ("mod", "fighter").
CTX = {
    "ship": ("", (20, 20, 20)),
    "ui": ("UI:", (110, 110, 110)),
    "mod": ("", (0, 70, 190)),         # each name carries its "X+" label
    "fighter": ("FTR:", (150, 80, 0)),
    "modkey": ("", (0, 70, 190)),      # this button is itself a modifier
    "macro": ("", (0, 140, 0)),
}
ORDER = ["ship", "ui", "mod", "fighter", "modkey", "macro"]

# SRV and on-foot bindings are not drawn (yet).
SKIPPED = {"srv", "onfoot"}
SRV_TAGS = {"VerticalThrustersButton", "SteeringAxis", "DriveSpeedAxis",
            "IncreaseSpeedButtonMax", "DecreaseSpeedButtonMax",
            "IncreaseSpeedButtonPartial", "DecreaseSpeedButtonPartial",
            "SteerLeftButton", "SteerRightButton", "ToggleDriveAssist",
            "RecallDismissShip"}


def context(tag):
    if "Buggy" in tag or tag in SRV_TAGS:
        return "srv"
    if tag.startswith("Humanoid") or tag.endswith("_Humanoid"):
        return "onfoot"
    if tag.startswith("UI_") or tag in ("CycleNextPanel", "CyclePreviousPanel",
                                        "CycleNextPage", "CyclePreviousPage"):
        return "ui"
    if tag.startswith("Order"):
        return "fighter"
    return "ship"


def is_stick(dev):
    return dev.startswith("231D")  # VKB's USB vendor ID


def bindings(path, wanted):
    """Yield (tag, analogue, device, key, modifiers, inverted) for each input
    bound on a device that `wanted(device)` accepts; SRV and on-foot are left out."""
    for action in ET.parse(path).getroot():
        if context(action.tag) in SKIPPED:
            continue
        inv = action.find("Inverted")
        inv = inv is not None and inv.get("Value") == "1"
        for sub in action:
            dev, key = sub.get("Device"), sub.get("Key")
            if not dev or not key or not wanted(dev):
                continue
            mods = [(m.get("Device"), m.get("Key")) for m in sub.findall("Modifier")]
            # A <Binding> is an analogue axis; <Primary>/<Secondary> are presses.
            yield action.tag, sub.tag == "Binding", dev, key, mods, inv


def load_binds(path):
    """Return {(device, key): {ctx: [names]}} and {device: [(axis, name, inv)]}."""
    buttons = defaultdict(lambda: defaultdict(list))
    axes = defaultdict(list)
    modkeys, unnamed = set(), set()
    combos = {}  # frozenset of pressed (device, key) -> friendly name
    for tag, analogue, dev, key, mods, inv in bindings(path, is_stick):
        if analogue:
            axes[dev].append((key.replace("Joy_", "").replace("Axis", ""),
                              AXIS_NAMES.get(tag, tag), inv))
            continue
        ctx = context(tag)
        if tag not in NAMES:
            unnamed.add(tag)
        name = NAMES.get(tag, tag)
        if mods:
            for m in mods:
                modkeys.add(m)
            name = "+".join(mod_label(m) for m in mods) + "+ " + name
            if ctx != "fighter":
                ctx = "mod"
        if key.startswith("Pos_") or key.startswith("Neg_"):
            axes[dev].append((key.replace("Joy_", "").replace("Axis", ""),
                              name + " (button)", False))
            continue
        buttons[(dev, key)][ctx].append(name)
        combos[frozenset([(dev, key), *mods])] = NAMES.get(tag, tag)
    for m in modkeys:
        buttons[m]["modkey"].append(f"MODIFIER (hold) = {mod_label(m)}+")
    if unnamed:
        print("No friendly name (raw tag shown):", ", ".join(sorted(unnamed)))
    return buttons, axes, modkeys, combos


# Field layouts: top-left of each 317x20 white field in the 1180x1065 template.
FIELD_W, FIELD_H = 317, 20
MCG_FIELDS = {
    34: (450, 107),                                                     # Ministick (top) PB
    22: (451, 154), 31: (451, 177), 29: (451, 200), 30: (451, 223), 32: (451, 246),  # MASTER MODE
    13: (844, 184), 11: (844, 207), 12: (844, 230), 9: (844, 253), 10: (844, 276),   # DC
    15: (49, 249),                                                      # AP OFF
    33: (54, 321),                                                      # Ministick (side) PB
    23: (54, 369), 27: (54, 392), 25: (54, 415), 26: (54, 438), 28: (54, 461),       # GATE CONT
    14: (844, 344), 16: (844, 409),                                     # LVLNG, GUN
    24: (844, 469), 35: (844, 492),                                     # FLIP, SAFE
    21: (54, 524), 18: (54, 547), 17: (54, 570), 19: (54, 593), 20: (54, 616),       # RESET
    6: (844, 629), 7: (844, 652),                                       # TRIGGER
    5: (54, 679), 1: (54, 702), 2: (54, 725), 4: (54, 748), 3: (54, 771),            # MANVR
    8: (444, 829),                                                      # Ring
}
# Files saved with VKBDevCfg (see README.md, "Files from VKBDevCfg"):
#   templates/<grip>-blank.*    diagram window, "Diagram" view, Save
#   templates/<grip>-buttons.*  diagram window, "Logical Level" view, Save
#   config/<grip>.mcr           macro export
TEMPLATES_DIR = HERE / "templates"
SEE_README = 'See README.md, "Files from VKBDevCfg".'


def find_template(grip, kind):
    """templates/<grip>-<kind>.<any extension> saved from VKBDevCfg, or None."""
    found = sorted(TEMPLATES_DIR.glob(f"{grip}-{kind}.*"))
    return found[0] if found else None


# Macros with the "+" box ticked in VKBDevCfg: they run on into the next macro.
# Where the .mcr stores this flag is not known yet, so it is listed here.
MCG_MACRO_CHAINS = {1, 3}

# VKBDevCfg macro export (config/<grip>.mcr), reverse-engineered and checked
# against VKBDevCfg: one 8-byte slot per macro (slot 1 = macro #1), holding 4
# two-byte actions. An action presses buttons together:
#   80|a  b   buttons a+1 and b+1 (e.g. 95 1C = 22 + 29)
#   aa    FF  button a+1 alone (assumed; not seen yet)
#   7F FF / FF FF   no function
CONFIG_DIR = HERE / "config"
MCR_SLOT = 8
MCR_SLOTS_END = 944  # a table follows; its meaning is unknown


def read_mcr(path):
    """Return {macro number: [tuple of buttons per action]} for non-empty macros."""
    data = path.read_bytes()
    macros = {}
    for n, off in enumerate(range(0, min(len(data), MCR_SLOTS_END), MCR_SLOT), start=1):
        actions = []
        for i in range(off, off + MCR_SLOT, 2):
            a, b = data[i], data[i + 1]
            if b == 0xFF and a in (0x7F, 0xFF):
                continue
            if a & 0x80:
                actions.append(((a & 0x7F) + 1, b + 1))
            elif b == 0xFF:
                actions.append((a + 1,))
            else:
                actions.append(f"?{a:02X}{b:02X}")
        if actions:
            macros[n] = actions
    return macros


def describe_action(action, dev, combos):
    """Elite action triggered by pressing `action`'s buttons together."""
    if isinstance(action, str):
        return action
    pressed = frozenset((dev, f"Joy_{b}") for b in action)
    return combos.get(pressed, "btn " + "+".join(map(str, action)))


def macro_assignments(grip):
    """{button: macro number or None if unreadable} from the saved Logical Level diagram."""
    shot = find_template(grip, "buttons")
    if shot is None:
        print(f"No templates/{grip}-buttons.*: macro buttons are left blank. {SEE_README}")
        return {}
    from vkbdevcfg import read_macro_buttons
    assigned = read_macro_buttons(shot)
    if not assigned:
        return {}
    for btn, n in assigned.items():
        if n is None:
            print(f"  WARNING: macro number on button {btn} unreadable in {shot.name}.")
    print(f"Macro buttons from {shot.name}:",
          ", ".join(f"{b} = #{n or '?'}" for b, n in sorted(assigned.items())))
    return assigned


def macro_labels(grip, dev, assigned, chains, combos):
    """Field text for each macro button, using config/<grip>.mcr when present."""
    path = CONFIG_DIR / f"{grip}.mcr"
    if not assigned:
        return {}
    if not path.is_file():
        return {btn: f"VKB macro #{n or '?'}" for btn, n in assigned.items()}
    content = read_mcr(path)
    labels = {}
    for btn, n in assigned.items():
        if n is None:
            labels[btn] = "VKB macro #? (unreadable)"
            continue
        numbers, steps = [n], list(content.get(n, []))
        while numbers[-1] in chains:
            numbers.append(numbers[-1] + 1)
            steps += content.get(numbers[-1], [])
        if not steps:
            labels[btn] = f"Macro #{n}: empty in {path.name}"
            print(f"  WARNING: button {btn} runs macro #{n}, which is empty in {path.name}")
            continue
        names = [describe_action(a, dev, combos) for a in steps]
        prefix = ""
        if all(x.startswith("Pips ") for x in names):
            prefix, names = "Pips ", [x[5:] for x in names]
        labels[btn] = (f"#{'+'.join(map(str, numbers))}: {prefix}"
                       + " › ".join(names))
    shown = set(assigned.values())
    shown |= {n + 1 for n in chains if n in shown}
    unassigned = sorted(set(content) - shown)
    if unassigned:
        print(f"  WARNING: macro(s) {', '.join(f'#{n}' for n in unassigned)} in {path.name}"
              " are not assigned to any button.")
    print(f"Macros from {path.name}:",
          "; ".join(f"button {b} = {t}".replace("›", ">") for b, t in sorted(labels.items())))
    return labels


SGF_FIELDS = {
    7: (64, 119), 18: (64, 142), 17: (64, 165), 20: (64, 188), 19: (64, 211),        # A4
    6: (454, 119), 14: (454, 142), 13: (454, 165), 15: (454, 188), 16: (454, 211),   # A3
    26: (844, 119), 10: (844, 142), 9: (844, 165), 11: (844, 188), 12: (844, 211),   # A1
    5: (844, 257),                                                      # MiniStick PB
    8: (64, 293), 4: (844, 313),                                        # B1, A2
    27: (64, 379), 28: (64, 402),                                       # Rapid fire
    25: (844, 394), 22: (844, 417), 21: (844, 440), 23: (844, 463), 24: (844, 486),  # C1
    2: (64, 474), 1: (64, 497),                                         # Trigger 1/2
    3: (64, 569),                                                       # Pinky D1
}
def font(size, bold=False):
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.truetype("arial.ttf", size)


def segments_for(btn, dev, buttons, macros):
    segs = []
    ctxs = buttons.get((dev, f"Joy_{btn}"), {})
    for c in ORDER:
        if c in ctxs:
            prefix = CTX[c][0]
            segs.append((c, (prefix + " " if prefix else "") + " / ".join(ctxs[c])))
    if btn in macros:
        segs.append(("macro", macros[btn]))
    return segs


def draw_field(d, x, y, segs, btn):
    x0, y0 = x * SCALE, y * SCALE
    w, h = FIELD_W * SCALE, FIELD_H * SCALE
    numf = font(15 * SCALE // 2)
    num = str(btn)
    nw = d.textlength(num, font=numf)
    d.text((x0 + w - nw - 4, y0 + h / 2), num, font=numf, fill=(170, 170, 170), anchor="lm")
    if not segs:
        return
    avail = w - nw - 16
    sep = "  \u00b7  "
    for size in range(13, 7, -1):
        f = font(size * SCALE)
        fb = font(size * SCALE, bold=True)
        total = sum(d.textlength(t, font=fb if i == 0 else f) for i, (_, t) in enumerate(segs))
        total += d.textlength(sep, font=f) * (len(segs) - 1)
        if total <= avail:
            break
    cx = x0 + 6
    for i, (c, t) in enumerate(segs):
        if i:
            d.text((cx, y0 + h / 2), sep, font=f, fill=(150, 150, 150), anchor="lm")
            cx += d.textlength(sep, font=f)
        ff = fb if i == 0 else f
        d.text((cx, y0 + h / 2), t, font=ff, fill=CTX[c][1], anchor="lm")
        cx += d.textlength(t, font=ff)


def draw_footer(d, top, title, axes_lines, notes):
    """Draw title, axes, legend and notes from `top` down; return the y below them."""
    x = 30 * SCALE
    y = top * SCALE
    d.text((x, y), title, font=font(14 * SCALE, bold=True), fill=(60, 60, 60))
    y += 26 * SCALE
    f = font(11 * SCALE)
    for line in axes_lines:
        d.text((x, y), line, font=f, fill=(40, 40, 40))
        y += 17 * SCALE
    y += 8 * SCALE
    lx = x
    for c, label in [("ship", "Ship"), ("ui", "UI: panel navigation"),
                     ("mod", "X+ = hold modifier X, then press"),
                     ("fighter", "FTR: fighter orders"),
                     ("macro", "VKB macro (not an ED bind)")]:
        d.rectangle((lx, y + 3 * SCALE, lx + 10 * SCALE, y + 13 * SCALE), fill=CTX[c][1])
        lx += 14 * SCALE
        d.text((lx, y), label, font=f, fill=(40, 40, 40))
        lx += d.textlength(label, font=f) + 18 * SCALE
    y += 22 * SCALE
    for n in notes:
        d.text((x, y), n, font=f, fill=(90, 90, 90))
        y += 17 * SCALE
    return y


def render(template, out, dev, fields, buttons, axes, footer_top, title, macros=None,
           notes=()):
    img = Image.open(template).convert("RGB")
    img = img.resize((img.width * SCALE, img.height * SCALE), Image.LANCZOS)
    d = ImageDraw.Draw(img)
    for btn, (x, y) in fields.items():
        draw_field(d, x, y, segments_for(btn, dev, buttons, macros or {}), btn)
    # merge same physical axis on one line
    merged = defaultdict(list)
    for ax, name, inv in sorted(axes.get(dev, [])):
        merged[ax].append(name + (" (inverted)" if inv else ""))
    axes_lines = ["Axes   " + "     ".join(f"{a}: {', '.join(n)}" for a, n in merged.items())]
    bottom = draw_footer(d, footer_top, title, axes_lines, notes)
    # The template's blank area below the footer is just padding: crop it off,
    # leaving about the same margin under the last line as on the left.
    img = img.crop((0, 0, img.width, min(img.height, bottom + 26 * SCALE)))
    unmapped = [k for (dv, k) in buttons if dv == dev
                and k.startswith("Joy_") and int(k[4:]) not in fields]
    if unmapped:
        print(f"WARNING {template.name}: bound but no field: {unmapped}")
    # An image viewer can briefly lock the file on Windows; retry a few times.
    for attempt in range(5):
        try:
            img.save(HERE / "out" / out, quality=95)
            break
        except OSError:
            if attempt == 4:
                raise
            time.sleep(0.5)
    print("wrote", HERE / "out" / out)


# Gamepad presets: there is no diagram to fill, so the binds are written as
# Markdown tables instead.
GAMEPAD = "GamePad"
# Xbox-layout names of the keys Elite writes as GamePad_<key>; the order here
# is also the order they are listed in.
PAD_LABELS = {
    "FaceDown": "A", "FaceRight": "B", "FaceLeft": "X", "FaceUp": "Y",
    "LBumper": "LB", "RBumper": "RB", "LTrigger": "LT", "RTrigger": "RT",
    "Back": "Back", "LThumb": "Left stick click", "RThumb": "Right stick click",
    "DPadUp": "D-pad up", "DPadDown": "D-pad down",
    "DPadLeft": "D-pad left", "DPadRight": "D-pad right",
    "LStickX": "Left stick X", "LStickY": "Left stick Y",
    "RStickX": "Right stick X", "RStickY": "Right stick Y",
}
DPAD = [(GAMEPAD, f"GamePad_DPad{d}") for d in ("Up", "Down", "Left", "Right")]
PAD_KEY = re.compile(r"(Pos_|Neg_)?GamePad_(.+)")
# Marks a row whose binds are not plain ship actions.
CTX_NOTES = {"ui": "panels", "fighter": "fighter"}
MD_WIDTH = 80  # markdownlint's default line length (MD013)

# Keyboard and mouse binds are listed too, grouped as in the game's Controls
# menu: (category, heading, tag pattern). The first pattern that matches the
# whole tag wins, so the order matters (YawCamera is a camera, not flight).
# Tables are printed in this order; anything unmatched is Ship/Miscellaneous.
KEYBOARD_DEVICES = ("Keyboard", "Mouse")
GROUPS = [
    ("General", "Interface mode", r"UI_.*|Cycle(Next|Previous)(Panel|Page)"),
    ("General", "Galaxy map", r"Cam(Pitch|Yaw|Translate|Zoom).*|GalaxyMapHome"),
    ("General", "Camera suite", r"PhotoCameraToggle|(Toggle)?VanityCamera.*|.*FreeCam.*|"
                                r"FocusDistance(Inc|Dec)|"
                                r"(Pitch|Yaw|Roll)Camera.*|ToggleRotationLock|FixCamera.*|"
                                r"QuitCamera|ToggleAdvanceMode|FStop.*"),
    ("General", "Holo-Me", r"CommanderCreator_.*"),
    ("General", "Store", r"Store.*"),
    ("General", "Colonisation placement", r".*(Settlement|Placement|ConstructionOption).*"),
    ("Ship", "Mode switches", r"UIFocus|Focus.*Panel|QuickCommsPanel|(Galaxy|System)MapOpen|"
                              r"ShowPGScoreSummaryInput|Pause|OpenCodexGoToDiscovery|"
                              r"PlayerHUDModeToggle|ExplorationFSSEnter|HeadLookToggle"),
    ("Ship", "Headlook", r"HeadLook.*"),
    ("Ship", "Multicrew", r"MultiCrew.*"),
    ("Ship", "Fighter orders", r"Order.*"),
    ("Ship", "Full Spectrum System Scanner", r"ExplorationFSS.*"),
    ("Ship", "Detailed Surface Scanner", r"(Exploration)?SAA.*"),
    ("Ship", "Flight", r"(Yaw|Roll|Pitch).*|.*Thrust.*|ForwardKey|BackwardKey|SetSpeed.*|"
                       r".*Throttle.*|ToggleFlightAssist|UseBoostJuice|HyperSuperCombination|"
                       r"Supercruise|Hyperspace|OrbitLinesToggle|UseAlternateFlightValues.*"),
    ("Ship", "Targeting", r"(Select|Cycle|Target).*Target.*|TargetWingman\d|"
                          r"TargetNextRouteSystem|.*Subsystem|SelectHighestThreat|WingNavLock"),
    ("Ship", "Weapons", r"(Primary|Secondary)Fire|.*FireGroup.*|DeployHardpoint.*"),
    ("Ship", "Cooling", r"ToggleButtonUpInput|DeployHeatSink"),
    ("Ship", "Miscellaneous", r".*"),
]
SHIP_ORDER = ["Flight", "Targeting", "Weapons", "Cooling", "Miscellaneous", "Mode switches",
              "Headlook", "Multicrew", "Fighter orders", "Full Spectrum System Scanner",
              "Detailed Surface Scanner"]
KEY_SYMBOLS = {
    "Slash": "/", "BackSlash": "\\", "Comma": ",", "Period": ".", "Minus": "-",
    "Equals": "=", "LeftBracket": "[", "RightBracket": "]", "Apostrophe": "'",
    "SemiColon": ";", "UpArrow": "Up", "DownArrow": "Down", "LeftArrow": "Left",
    "RightArrow": "Right", "Grave": "Grave (backtick)",
}


def control_group(tag):
    """(category, heading) of an action in the game's Controls menu."""
    return next(g[:2] for g in GROUPS if re.fullmatch(g[2], tag))


def words(name):
    """Split CamelCase and snake_case: "LeftShift" -> ["Left", "Shift"]."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ",
                  name).replace("_", " ").split()


# Tag prefixes that repeat the keyboard table's heading ("ExplorationFSSQuit"
# under "Full Spectrum System Scanner" is just "Quit").
GROUP_PREFIXES = r"ExplorationFSS|ExplorationSAA|MultiCrew|CommanderCreator_|Order"


def md_name(tag, under_heading=False):
    """Friendly name of an action; without one, the tag split into words
    ("ExplorationFSSQuit" -> "Exploration FSS quit", or "Quit" under its
    group's heading)."""
    name = NAMES.get(tag) or AXIS_NAMES.get(tag)
    if not name:
        bare = re.sub(r"(Button|Input)$", "", tag)
        if under_heading:
            bare = re.sub(f"^({GROUP_PREFIXES})", "", bare) or bare
        first, *rest = words(bare)
        name = " ".join([first, *(w if w.isupper() else w.lower() for w in rest)])
    return name[:1].upper() + name[1:]


def key_label(inp):
    """Readable name of a keyboard or mouse input: Key_LeftShift -> "Left Shift"."""
    dev, key = inp
    if dev == GAMEPAD:
        return pad_label(inp)
    m = re.fullmatch(r"(Pos_|Neg_)?(?:Key|Mouse)_(.+)", key)
    if not m:
        return key
    sign, name = m[1], m[2]
    if dev == "Mouse" and name == "ZAxis" and sign:
        return "Wheel up" if sign == "Pos_" else "Wheel down"
    label = ("Mouse " if dev == "Mouse" else "") + (KEY_SYMBOLS.get(name) or " ".join(words(name)))
    return label + {"Pos_": " +", "Neg_": " -"}.get(sign, "")


def pad_label(inp):
    """Readable name of a (device, key) input in a gamepad preset."""
    dev, key = inp
    m = PAD_KEY.fullmatch(key) if dev == GAMEPAD else None
    if not m:
        # A modifier on another device: Key_LeftControl -> "Left Control (keyboard)".
        return f"{key_label(inp)} ({dev.lower()})"
    label = PAD_LABELS.get(m[2], m[2])
    # A trigger pulled as a button is written Pos_GamePad_LTrigger: just "LT".
    if m[1] and not m[2].endswith("Trigger"):
        label += " +" if m[1] == "Pos_" else " -"
    return label


def pad_order(inp):
    dev, key = inp
    m = PAD_KEY.fullmatch(key) if dev == GAMEPAD else None
    names = list(PAD_LABELS)
    return (m is None, names.index(m[2]) if m and m[2] in names else len(names), key)


def md_table(header, rows):
    """Markdown table with padded columns, so it also reads well as plain text."""
    widths = [max(3, *(len(r[i]) for r in [header, *rows])) for i in range(len(header))]

    def line(cells, pad=" "):
        return "| " + " | ".join(c.ljust(w, pad) for c, w in zip(cells, widths)) + " |"

    return [line(header), line([""] * len(header), "-"), *map(line, rows)]


def gamepad_markdown(path):
    """The gamepad, keyboard and mouse binds of `path` as a Markdown document."""
    axes = defaultdict(list)                          # input -> [names]
    presses = defaultdict(lambda: defaultdict(list))  # (mods, ctx) -> input -> [names]
    modkeys = set()
    for tag, analogue, dev, key, mods, inv in bindings(path, lambda d: d == GAMEPAD):
        if analogue:
            axes[(dev, key)].append(md_name(tag) + (" (inverted)" if inv else ""))
            continue
        modkeys.update(mods)
        mods = tuple(sorted(mods, key=pad_order))
        presses[(mods, context(tag))][(dev, key)].append(md_name(tag))
    groups = sorted(presses, key=lambda g: ([pad_order(m) for m in g[0]], ORDER.index(g[1])))

    def hold(mods, ctx):
        label = " + ".join(map(pad_label, mods)) or "—"
        return label + (f" ({CTX_NOTES[ctx]})" if ctx in CTX_NOTES else "")

    lines = [f"# Elite Dangerous binds ({path.stem})", "",
             f"Gamepad, keyboard and mouse binds from `{path.name}`,",
             "General and Ship controls only."]

    def section(title, intro, header, rows, level=3):
        if rows:
            lines.extend(["", "#" * level + " " + title, "", *intro, *md_table(header, rows)])

    lines += ["", "## Gamepad"]
    section("Sticks and triggers", [], ["Control", "Action"],
            [[pad_label(a), " · ".join(axes[a])] for a in sorted(axes, key=pad_order)])

    # Plain presses; the D-pad has its own table below.
    plain = defaultdict(list)
    for mods, ctx in groups:
        if not mods:
            prefix = CTX[ctx][0] + " " if CTX[ctx][0] else ""
            for inp, names in presses[(mods, ctx)].items():
                plain[inp].append(prefix + " / ".join(names))
    for m in modkeys:
        if m[0] == GAMEPAD:
            plain[m].append("Modifier (hold)")
    section("Buttons", [], ["Button", "Action"],
            [[pad_label(b), " · ".join(plain[b])]
             for b in sorted(plain, key=pad_order) if b not in DPAD or b in modkeys])

    section("D-pad", ["Hold the button in the first column, then press the D-pad.", ""],
            ["Hold", "Up", "Down", "Left", "Right"],
            [[hold(*g), *(" / ".join(presses[g].get(d, [])) for d in DPAD)]
             for g in groups if any(d in presses[g] for d in DPAD)])

    section("Other combos", [], ["Hold", "Press", "Action"],
            [[hold(*g), pad_label(inp), " / ".join(presses[g][inp])]
             for g in groups if g[0]
             for inp in sorted(presses[g], key=pad_order) if inp not in DPAD])

    # Keyboard and mouse: one table per Controls menu group, actions in file
    # order (which follows the menu).
    keys = defaultdict(lambda: defaultdict(list))     # (category, heading) -> tag -> [keys]
    for tag, analogue, dev, key, mods, inv in bindings(path, lambda d: d in KEYBOARD_DEVICES):
        combo = " + ".join(f"`{key_label(i)}`" for i in [*mods, (dev, key)])
        keys[control_group(tag)][tag].append(combo + (" (inverted)" if analogue and inv else ""))
    for cat, order in (("General", [h for c, h, _ in GROUPS if c == "General"]),
                       ("Ship", SHIP_ORDER)):
        present = [h for h in order if (cat, h) in keys]
        if present:
            lines += ["", f"## {cat} controls (keyboard and mouse)"]
        for h in present:
            section(h, [], ["Action", "Keys"],
                    [[md_name(t, under_heading=True), " or ".join(k)]
                     for t, k in keys[(cat, h)].items()])

    lines += ["", "## Notes", "",
              "- Gamepad buttons are named as on an Xbox pad: A is the bottom face",
              "  button.",
              "- `UI:` binds and rows marked (panels) apply while a panel or menu",
              "  has focus.",
              "- Rows marked (fighter) are fighter orders.",
              "- `A` + `B` means hold A, then press B.",
              "- SRV and On foot binds are not listed."]
    if any(len(l) > MD_WIDTH for l in lines):
        # Table rows cannot be wrapped; tell markdownlint so.
        lines[4:4] = ["", "<!-- markdownlint-disable-file MD013 -->"]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("binds", nargs="?", type=Path,
                        help=".binds file (default: the preset Elite has active)")
    args = parser.parse_args()
    binds = args.binds or active_binds()
    print("Reading", binds)
    (HERE / "out").mkdir(exist_ok=True)
    devices = {dev for _, _, dev, *_ in bindings(binds, lambda d: True)}
    if GAMEPAD in devices:
        if not any(map(is_stick, devices)):
            out = HERE / "out" / "gamepad.md"
            out.write_text(gamepad_markdown(binds), encoding="utf-8", newline="\n")
            print("Gamepad preset (no stick binds): writing Markdown, not diagrams.")
            print("wrote", out)
            return
        print("Preset also binds the gamepad; only the sticks are drawn.")
    buttons, axes, modkeys, combos = load_binds(binds)
    preset = binds.stem
    stick = {MCG: "R-stick", SGF: "L-stick"}
    mods_note = "Modifiers:  " + "    ".join(
        f"{mod_label(m)}+ = {MOD_LABELS.get(m, (None, m[1]))[1]} ({stick.get(m[0], m[0])})"
        for m in sorted(modkeys, key=mod_label))
    common = ["Number at right of each field = DirectInput button."]
    if modkeys:
        common.append(mods_note)
    for grip, dev, fields, footer_top, title, chains in (
            ("mcg-ultimate", MCG, MCG_FIELDS, 885, "Right stick — Gunfighter MCG Ultimate",
             MCG_MACRO_CHAINS),
            ("space-gunfighter-l", SGF, SGF_FIELDS, 740, "Left stick — Space Gunfighter L",
             set())):
        blank = find_template(grip, "blank")
        if blank is None:
            print(f"No templates/{grip}-blank.*: skipping that stick. {SEE_README}")
            continue
        macros = macro_labels(grip, dev, macro_assignments(grip), chains, combos)
        notes = list(common)
        if macros:
            notes.append(f"Green fields run VKB macros (config/{grip}.mcr);"
                         " #1+2 = macro 1 running on into macro 2.")
        render(blank, f"{grip}-filled.png", dev, fields, buttons, axes, footer_top,
               f"{title}  ({preset})", macros=macros, notes=notes)

if __name__ == "__main__":
    main()
