# Architecture

Kodi add-on `service.nvda.screenreader`: a service that polls Kodi's GUI about 10 times a second and speaks through
NVDA's Controller Client. Target: Kodi 19 to 21 on Windows x64, **Python 3.8** (no newer syntax, no third-party modules).
GPL-2.0-only. It never speaks while Kodi is not the foreground window.

| File (under `resources/lib`) | Purpose | Interface used by the others |
|---|---|---|
| `kodi.py` | Kodi API helpers | `info cond tr ktr setting_bool setting_int log debug log_exception` |
| `textutil.py` | Text to speech clean-up | `clean(text)`, `unique(texts)` |
| `speech.py` | NVDA output, speech and braille | `speak(texts, interrupt)`, `stop()` |
| `player.py` | Playback announcements | `PlaybackWatcher.poll()`, `.status()` |
| `main.py` | Service loop and commands | receives `NotifyAll(service.nvda.screenreader,COMMAND)` |
| `skinxml.py` | Evaluates the skin's window XML | see below |
| `readers/` | One reader per kind of window | see below |
| `keymap.py` | Keyboard shortcuts | `ensure_installed()`, `install()`, `remove()`, `shortcuts()` |

## skinxml.py
`get_window(xmlfile)` returns a cached `SkinWindow` or None; it never raises. `xmlfile` is the value of the infolabel
`Window.Property(xmlfile)`: a bare name of the current skin, or the full path of an add-on's own window.
Every method evaluates visibility and labels at call time, and returns clean text.
- `texts(exclude_ids=())`: static visible texts of the window (labels, fadelabels, textboxes outside lists), reading order
- `control_type(control_id)`: the skin's raw type name (`'button'`, `'radiobutton'`, `'edit'`, `'list'`, `'panel'`...) or None
- `control_label(control_id)`: label set by Kodi's code if any, else the one defined in the skin, or ''
- `control_value(control_id)`: second label of a button (its current choice), or ''
- `item_texts(container_id)`: visible texts of the focused item, from the focused layout
- `resolve(text, container_id=None)`: expands `$INFO $VAR $LOCALIZE $ADDON $ESCINFO $NUMBER $EXP`, string ids and nested forms

## readers/
`readers/__init__.py` exports `get_reader(window_id)`, which returns a new Reader. A Reader has:
- `title()` str: name of the window, plus the heading for dialogs
- `intro()` list: texts to speak once on opening (for example the message of a confirmation)
- `focus(control_id)`: `Focus` (see `readers/focus.py`) or None when there is nothing to say
- `poll()` list: changes to speak while focus stays put (typed characters, progress...), usually `[]`
- `item_details(control_id)` list: details of the current item, on request (plot, year, rating...)
- `window_details()` list: the whole window, on request

## Commands
`REPEAT` `ITEM_DETAILS` `WINDOW_DETAILS` `PLAYBACK_STATUS` `STOP_SPEECH` `TOGGLE_SPEECH` `HELP`

## Settings
bool: `enabled` `braille` `speak_roles` `speak_position` `speak_descriptions` `echo_characters` `speak_playback`
`speak_seek` `speak_notifications` `speak_progress` `log_speech`; int: `auto_details_delay` (seconds, 0 = off), `poll_interval` (ms).
With `log_speech` everything spoken goes to kodi.log as `[service.nvda.screenreader] SPEAK [...]` even without focus.

## Strings
Each area owns a JSON file in `tools/strings`: `{"32000": {"en": "...", "it": "..."}}`. `tools/make_strings.py` merges them
into `resources/language/resource.language.{en_gb,it_it}/strings.po`; the .po files are never edited by hand. Reuse Kodi's own
strings through `ktr()` when they exist. Ids: core 32000-32099, readers 32100-32199, settings 32200-32299, keymap/help 32300-32399.

## Pitfall
Objects returned by `Window.getControl()` are raw pointers. Calling `getLabel()`, `getLabel2()` or `getText()` on one kills Kodi if
the `xbmcgui.Window` object was already destroyed (so never chain `Window(w).getControl(i).getLabel2()`: keep the window in a
variable) or, more rarely, if the window closes in between. Never do it while polling; prefer infolabels and `skinxml`. The settings
and smart playlist readers do it once per focus change, after focus has settled, because nothing else gives the value of settings
that are lists of choices.

## The grid of the TV guide

In Kodi 21 the `epggrid` control answers as a container whose items are the channels: `Container(id).ListItem.` is
the channel of the row with what is on air now, whatever programme is selected, and `CurrentItem` is empty. Only the
bare `ListItem.` is the selected programme (see `GuideProgramme` in `readers/items.py`). A channel without a guide has
one untitled programme that lasts for days.
