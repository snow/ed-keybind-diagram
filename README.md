# ED Keybind Diagram

Fills VKBSim's blank joystick diagrams with the bindings from an Elite
Dangerous `.binds` file, so you get a printable cheat sheet for each stick.

Supported sticks:

- **Gunfighter MCG Ultimate**: right hand, flight stick (`231D0125`)
- **Space Gunfighter L**: left hand, thrusters (`231D0127`)

A preset bound to a gamepad instead of the sticks is written as a Markdown
cheat sheet with its gamepad, keyboard and mouse binds; see
[Gamepad presets](#gamepad-presets).

## Requirements

- Python 3.10 or newer
- [Pillow](https://pypi.org/project/pillow/)
- Windows fonts Segoe UI (falls back to Arial)

```bash
python -m pip install pillow
```

Macro labels also need Windows 10 or 11 for its built-in OCR, NumPy,
OpenCV and the `winrt` bindings:

```bash
python -m pip install numpy opencv-python winrt-Windows.Media.Ocr \
    winrt-Windows.Graphics.Imaging winrt-Windows.Storage.Streams
```

## Files from VKBDevCfg

The diagrams and macros come from VKB's configuration tool, VKBDevCfg. Save
these for each stick before the first run, and again after changing its
buttons or macros. `<grip>` is `mcg-ultimate` or `space-gunfighter-l`.

1. Open VKBDevCfg and select the stick.
2. Click **Visual Mapping**. The diagram window opens in **Logical Level**
   view.
3. Click the **Save** button to the right of the MF logo, and save the image
   as `templates/<grip>-buttons.jpg`. It shows each field's button number
   and which buttons run macros.
4. Choose **Diagram**, click the same **Save** button, and save the image as
   `templates/<grip>-blank.jpg`. This is the blank diagram the script fills.
   (The Load and Save next to **Diagram** are a different pair.)
5. For a stick with macros, save them from the **Macro** tab as
   `config/<grip>.mcr`. It tells the script what each macro does.

Any image extension works for the two templates. Without a `-blank` image the
stick is skipped; without the `-buttons` image or the `.mcr`, macro buttons
are left blank or show only their macro number.

`templates/` and `config/` hold your own VKBDevCfg data, so both are
git-ignored.

VKBDevCfg v0.93.89 labels the MCG Ultimate's MANVR hat the wrong way round in
its diagram: it shows L = 3 and R = 4, but the hardware sends L = 4 and
R = 3. The script's field table (`MCG_FIELDS`) uses the hardware numbers. If
your stick or VKBDevCfg version labels a button differently from what the
hardware sends, fix that button's entry in `MCG_FIELDS` / `SGF_FIELDS`.

## Usage

Run with no argument to draw the preset Elite currently has active:

```bash
python fill_diagrams.py
```

The script looks in
`%LOCALAPPDATA%\Frontier Developments\Elite Dangerous\Options\Bindings`
and reads `StartPreset.4.start` (or the older `StartPreset.start`). That
file names the active preset for each control category: General, Ship, SRV
and On foot. Only General and Ship are considered; the script then picks the
newest matching `<preset>.<major>.<minor>.binds` file:

- The Ship preset is used when it is a custom one, otherwise the General
  preset.
- Built-in presets such as `KeyboardMouseOnly` have no `.binds` file in that
  folder, so they cannot be drawn.
- SRV and On foot bindings are skipped, even when they are in the same
  `.binds` file.

Or pass any `.binds` file:

```bash
python fill_diagrams.py "path/to/My Preset.4.2.binds"
```

The script writes two PNGs to `out/`, at 2× the template resolution and
cropped just below the notes:

- `out/mcg-ultimate-filled.png`
- `out/space-gunfighter-l-filled.png`

It prints a `WARNING` for any button that is bound in the file but has no
field on the diagram.

## Gamepad presets

When the preset has gamepad binds (`Device="GamePad"`) and none on the VKB
sticks, there is no diagram to fill. The script writes `out/gamepad.md`
instead and leaves the PNGs alone. The VKBDevCfg files are not needed for
this.

The file has three parts. SRV and On foot binds are left out of all of
them.

**Gamepad**, with one table each for:

- **Sticks and triggers**: analogue axes.
- **Buttons**: plain presses, and which buttons are held as modifiers.
- **D-pad**: one row per held modifier, one column per direction. `—` is
  the D-pad on its own.
- **Other combos**: modifier combos on any other button.

Buttons are named as on an Xbox pad, so `GamePad_FaceDown` is `A`. A
modifier on another device is shown with its device, for example
`Left Control (keyboard)`. `UI:` and rows marked `(panels)` are panel
navigation; rows marked `(fighter)` are fighter orders.

**General controls** and **Ship controls**: every keyboard and mouse bind,
in one table per section of the game's Controls menu (Interface mode,
Galaxy map, Flight, Targeting, and so on). Actions keep the game's order.
A combo is written `` `Left Shift` + `/` ``: hold the first key, then press
the last. An action with two binds lists both, joined by "or".

`GROUPS` in the script assigns each action to a section by its `.binds`
tag. An action that matches no pattern goes under Ship, Miscellaneous.
Actions without an entry in `NAMES` are named from their tag, so
`ExplorationFSSQuit` shows as `Quit` under the FSS heading.

A preset that binds both the sticks and a gamepad is drawn as stick
diagrams only.

## Reading the diagrams

Each field lists every action on that button, separated by `·`. Plain
presses come first, then modifier combos. The first action is bold; the rest
are colour-coded by context:

| Colour | Prefix | Meaning                                       |
| ------ | ------ | --------------------------------------------- |
| Black  | none   | Ship action                                   |
| Grey   | `UI:`  | Panel navigation                              |
| Blue   | `X+`   | Hold modifier X, then press                   |
| Orange | `FTR:` | Fighter order (shown with its modifier)       |
| Blue   | none   | `MODIFIER (hold)`: this button is a modifier  |
| Green  | none   | VKB macro, not an Elite bind                  |

Modifier labels:

- `P+`: Pinky D1 (left stick)
- `G+`: GATE CONT push (right stick)
- `M+`: MASTER MODE push (right stick)

A button used as a modifier but not in `MOD_LABELS` is shown by stick and
number instead, for example `R21+` for right-stick button 21. Every modifier
in use is listed under the diagrams.

The small grey number at the right of each field is the DirectInput button
number. Axes, the colour legend and notes are printed under each stick.

## Project layout

```text
fill_diagrams.py                     Script
vkbdevcfg.py                         Reads macro buttons from a saved diagram
templates/                           Saved from VKBDevCfg (git-ignored)
  <grip>-blank.jpg                     Diagram view: filled by the script
  <grip>-buttons.jpg                   Logical Level view: macro buttons
config/                              Saved from VKBDevCfg (git-ignored)
  <grip>.mcr                           Macro export
out/                                 Generated files (git-ignored)
  <grip>-filled.png                    Filled stick diagram
  gamepad.md                           Gamepad preset cheat sheet
```

## How it works

1. `load_binds()` parses the `.binds` XML and keeps only bindings on the two
   VKB devices. It groups them by button and context (ship, UI, modifier
   combo, fighter), marks every button used as a modifier, and collects
   analogue axes separately. SRV and On foot actions are dropped here, and
   actions without a friendly name are listed on the console.
2. `MCG_FIELDS` and `SGF_FIELDS` map each button number to the top-left
   corner of its white field. Coordinates are in template pixels
   (1180 × 1065); every field is 317 × 20 px.
3. `macro_assignments()` reads `templates/<grip>-buttons.*` (see
   `vkbdevcfg.py`). Macro fields are the bright green ones. The button number
   in the grey box beside each one, and the small `#N` macro number, are read
   with Windows OCR over several zoom and crop variants; the most frequent
   reading wins. A macro number that cannot be read shows `#?` and a
   warning.
4. `macro_labels()` reads `config/<grip>.mcr`, the macro file exported from
   VKBDevCfg for that grip (named like its templates, e.g.
   `mcg-ultimate.mcr`). Each macro step is matched against the binds, so a
   step that presses 22 + 29 is shown as the Elite action bound to that
   combo (`M+ Pips reset` shows as `Pips reset`). Without the file, macro
   buttons just show their macro number. Macros found in the file that no
   button runs are reported as a warning.
5. `render()` upscales the blank template, writes each field's text
   (shrinking the font until it fits), then draws the axes and legend in the
   empty area below the stick and crops the blank space under them.

For a gamepad preset, `main()` skips steps 1 to 5 and calls
`gamepad_markdown()`. It groups the gamepad binds by held modifier and
context, and the keyboard and mouse binds by Controls menu section
(`control_group()`), then builds the tables. Both paths read the `.binds`
file through `bindings()`.

## Adapting it

- **Different binding names**: add entries to `NAMES` (buttons) or
  `AXIS_NAMES` (axes). Unknown actions fall back to their raw `.binds` tag.
- **New modifier button**: modifiers are picked up from the `.binds` file
  automatically. To give one a short label, add its `(device, key)` pair to
  `MOD_LABELS`.
- **Different device IDs**: change `MCG` and `SGF`. The ID is the `Device`
  attribute in the `.binds` file.
- **Button remapped in VKBDevCfg**: update the button number in
  `MCG_FIELDS` / `SGF_FIELDS`. Macro buttons follow the saved Logical Level
  diagram; save it again after changing them.
- **Another stick**: add a blank template, measure its fields, and add a
  field table and a `render()` call in `main()`.
- **Different gamepad button names**: change `PAD_LABELS`, for example to
  Cross / Circle / Square / Triangle for a PlayStation pad.

## Known gaps

- Which macros run on into the next one (`MCG_MACRO_CHAINS`, the "+" box in
  VKBDevCfg) is set in the script; it has not been found in the `.mcr`.
- The VKBDevCfg profile (`.cfg`) is encrypted, so the button-to-macro
  assignment is read from the saved Logical Level diagram instead.
- Field positions in `MCG_FIELDS` / `SGF_FIELDS` match diagrams saved by
  VKBDevCfg v0.93.89. If a later version draws them elsewhere, the text will
  be misplaced.
- The `.mcr` layout is reverse-engineered: 8-byte slot per macro, four
  two-byte actions, `80|a b` = buttons a+1 and b+1 together. It was checked
  against one VKBDevCfg screenshot. Single-button steps and the table at
  byte 944 are not decoded yet.
- Stick diagrams show joystick binds only; keyboard and mouse binds are
  listed for gamepad presets only.
- The Controls menu sections in `GROUPS` are matched by tag name and were
  checked against the game's action list by eye. They may not match the
  menu exactly, for example Colonisation placement.
- General and Ship controls are both read from the one `.binds` file
  picked for the run. If `StartPreset.4.start` names different presets
  for the two, the General controls shown are the ones in the Ship
  preset.
- A preset that mixes stick and gamepad binds gets stick diagrams only; its
  gamepad binds are not written anywhere.
- Gamepad support was checked against one Xbox-layout preset. A stick
  pushed as a button (`Pos_` / `Neg_` key) shows as `+` / `-`, not as a
  direction.

## TODO

- [ ] Read the macro "+" (run on into next macro) flags from the `.mcr`
  file instead of `MCG_MACRO_CHAINS`.
- [ ] Draw SRV and On foot bindings, read from the presets active for those
  categories.
