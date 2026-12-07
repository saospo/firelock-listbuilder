# firelock-listbuild
### Fast TTS Listbuilding (with blind names) in the Nuclear Age

## 1. Introduction

I built this a while back (claude helped a bit too) and a lot of corrections based on an architectural approach I'd come up with a while back. It was *really* annoying to have to manually rename a bunch of blinds every time I wanted to play a game. Even if I'd renamed a bunch of conscripts in a sheet containing my army list, I'd have to copy/paste into TTS in the second stage of a blind for each one. Hence this script.

Recently (12/7) I mentioned that I'd built this and a few community members seemed interested. So, post-elbow-grease here she is. May it bring you as much joy and time saving as it's brought me.

## 2. Installation
1. First: go and download the official TTS mod. https://steamcommunity.com/sharedfiles/filedetails/?id=2951363920. Then run TTS with the mod installed. This is *extremely* important because it creates the mod folder and populates the files which this script reads to generate unit name schemas. If you're reading this you probably want to play the game anyway so why not just go and do that?
2. Make sure you have Python 3 downloaded. Note that if you're on Windows, you'll run this script by calling ```py path/to/script/firelock-listbuild.py [arguments]``` but on Mac or Linux you'll be calling ```python3 path/to/script/firelock-listbuild.py [arguments]```. Windows users (when installing Python from python.org) MUST tick **"Add python.exe to PATH"** on the first screen of the installer, or `py` may not be recognized.
3. Download all the files from this repo. Make sure they stay in the same folder! I recommend that you put them in an easy-to-remember folder exclusively for this script. Example: ![img.png](example-installation.png)

## 3. Notes on Running (Using the Script)
1. Make your list file. If you're on Mac, textedit saves rich text by default so make sure to make your file save as plaintext!
   - If you use headers, you can title them anything containing one of the keywords and put them in any order. The key columns are "unit"/"name"/"nickname" which tells the script what unit you have, and "pseudonym"/"blind"/"alias"/callsign"/"codename" which contains blind name information. Column names are matched based on partial name matches. leftmost first: if you have "Points per unit" to the left of "unit"... points per unit will be treated as unit names and you'll get errors.
   - If you don't use headers, no problem! unit names should be the first column, blind names are the second columns.
2. **You don't need a list file.** Leave out the list argument and the script will ask you to paste. Copy the cells straight out of your spreadsheet, paste them into the terminal, then on a new line press:
   - **Ctrl-Z then Enter** on Windows
   - **Ctrl-D** on Mac/Linux

   Windows Terminal may ask if you're sure about pasting multiple lines: click "Paste anyway".
3. If you have nonstandard install folders, change settings.json so that the filepaths for your particular OS have the correct filepaths for where your TTS mods are, where your saved objects go in TTS, etc. *MOST PEOPLE CAN IGNORE THIS STEP* since the defaults should be where your stuff is. Just copy this from right click -> filepath, courtesy of your OS, but IF YOU'RE ON WINDOWS you need to add a second backslash (so folder divisions are like User\\Subfolder) or replace backslashes with forward slashes. Mac users: hold **Option** while right-clicking a folder to get "Copy … as Pathname". Usually you'll only need to change `tts_folder`; the other two paths are relative to it.
4. Aliases, if you choose to use them, allow you to set alternate titles for the various units you have. The way they work is that you specify the full book name of the unit and then give all the possible names which correspond to that. E.g. ```"Carabiner Horse": ["Carabiner", "honse", "horse"]```. The script will invert this when it's run, so any of the aliases will match the formal name (as well as the standard formal name). The aliases always go in square brackets, even if there's only one: `"Carabiner Horse": ["honse"]`.
5. To run the script, open a terminal in the script's folder:
   - **Windows:** open the folder in File Explorer, click the address bar, type `cmd` and press Enter.
   - **Mac:** right-click the folder in Finder → Services → New Terminal at Folder.
   - **Linux:** you know what you're doing.
6. The products are generated json files corresponding to a TTS bag filled with renamed blinds in state 2 (unidentified) which can be found in your "Saved Objects" in TTS. So you run this script, go to TTS, spawn the saved bag, and unpack it: you're then ready to play!
7. You can add these lines anywhere in your list file (CSV/TSV lists only):
   - `# faction: Federal States-Army`: tells the script which faction to use. **Recommended**; otherwise it guesses from your units.
   - `# classic`: use the classic standees (same as `--classic`).
   - `# no assets`: leave out the faction's dice, cards and tokens.
8. If a unit doesn't match, the script skips it and prints a warning telling you which line. Use `--strict` if you'd rather it write nothing at all. The script only looks inside one faction's units, so units that share a name across factions (e.g. Recoilless Rifles for Lupes and Feds) are only a problem if it guesses the wrong faction. Add a `# faction:` line to your list to be sure.
9. Fixed wing aircraft don't need blinds, they just get put in the bag
10. By default, bags spawned by the script contain factional dice, order cards, and tokens. You can stop this by adding ```# no assets``` to your list file.
11. The generated .json files defining the TTS bags contain the unit names. You *can* run the script for someone else and you will never see their units even in TTS and command line, but if you open the raw json you will.
12. Note that "alias" in a header means the *blind name* column. It has nothing to do with the aliases file below.

## 4. Arguments
- `list`: the path to the file containing the list. doesn't need a flag, it's just a positional argument.
- `--name "your_bag_name_here"`: the name the Saved Object will have, and also which the bag will have inside TTS. *THIS IS A REQUIRED ARGUMENT*
- `--mod "Path/To/The/TTS/SubMod/You/Are/Using.json"`: allows you to build a list using a submod. Because of the structure of the script you don't need special aliases: the script will look up what the titles are based on the TTS modfile. The mod has to name stuff in the same way as the standard TTS modfiles.
- `--aliases "path/to/the/aliases/youre/using/if/not/default.json"`: allows you to point to custom aliases. the default value here is the aliases.json file which should be in the same folder as this script
- `--out "path/to/output/file/and/folder.json"`: allows you to point to a specified output file. Overrides --name for the purposes of the file saved into TTS, but --name is still used for the name of the object inside TTS. default is what you've set in settings.json, with the name specified in --name.
- `--stdout`: outputs the json-format output to the command line and not a file/TTS
- `--force`: overwrites an output file if there's already one with the specified name
- `--strict`: if there's an issue with any line in the list, will bork it. It'll write nothing to the list. 
- `--classic`: use classic standees. you can also specify this in your list file! but sometimes it's easier on the command line

## Quick Example

Save this as `my-list.txt` in the script's folder:

```
# faction: Federal States-Army
Unit,Pseudonym
"Type 71 ""Tusker-K"" MBT",Hammer 1
Reservists,Lima 1
Reservists,Lima 2
```

Then run:

`py firelock-listbuild.py my-list.txt --name "My Army"` (Windows)
`python3 firelock-listbuild.py my-list.txt --name "My Army"`     (Mac/Linux)


In TTS: Objects → Saved Objects → My Army.

## 5. Troubleshooting

| You see | Fix |
|---|---|
| `'py' is not recognized` / `command not found: python3` | Install Python 3 (Windows: tick "Add python.exe to PATH"). |
| `Missing settings.json` | Keep all the files from this repo in the same folder. |
| `Mod folder not found` / `Firelock mod not found` | Subscribe to the mod and load it in TTS once. If you still see it, fix the paths in `settings.json`. |
| `Saved Objects folder not found` | Check `tts_folder` / `saved_objects` in `settings.json`. |
| `Invalid \escape` | Backslashes in `settings.json`: use `/` or `\\` instead. |
| `... already exists (use --force to overwrite)` | Pick a different `--name`, or add `--force`. |
| `warning: '...' not found in <faction>` | Check spelling, add an alias, or check your `# faction:` line. |
| `warning: '...' is ambiguous: A \| B` | Use more of the unit's name, or add an alias. |
| `warning: '...' has no pseudonym` | Fill in the blind name; that unit was skipped. |
| `warning: pseudonym '...' used more than once` | Two units share a blind name. Both are still in the bag, so rename one. |
| `warning: unknown faction '...'` | Check the spelling on your `# faction:` line. |
| `Couldn't match any units to a faction` | None of your unit names matched. Check your columns and spelling. |
| The script just sits there after pasting | You need the end-of-input key: Ctrl-Z then Enter (Windows), Ctrl-D (Mac/Linux). |
| The bag isn't in Saved Objects | Check the "Wrote ..." path the script printed against your TTS folder. |
