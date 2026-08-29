# LR2TableDBGen

Generate LR2 (Lunatic Rave 2) table folders from bmstable websites.

## GUI Usage

1. Run `python gui.py`
2. Select `LR2.exe` (or its variants) — the app reads `song.db` and config paths from the executable
3. Use **Add** to add table URLs (e.g. `https://stellabms.xyz/st/table_rec.html`)
4. **Update** refreshes the selected table, **Update All** refreshes every table
5. Downloaded tables are cached locally (`tablecache/`) so a single-table update
   does not wipe other tables from `song.db`
6. After each update the tool **automatically registers BMSTABLE in the LR2
   jukebox** — it writes the folder rows into `song.db`'s `folder` table and
   ensures `LR2files\CustomFolder\BMSTABLE\` is listed in `config.xml`
   (`<jukebox>`). No manual delete/re-add step is needed.
7. Profit

The subscribed table list and each table's metadata (name/symbol/count/update
time) live in `song.db` (`lr2tabledbgen_tables` table), so they follow the game
data around. `config.json` only stores tool-level settings (proxy, LR2 path).

## CLI Usage

`python lr2tabledbgen.py` — same job without the GUI; reads settings from `config.json` and the subscribed table list from `song.db`. It also auto-registers BMSTABLE in the jukebox (folder table + `config.xml`).

1. Modify variables (PROXY, TABLE_LIST, LR2PATH) in lr2tabledbgen.py — or fill `config.json` via the GUI
2. Run script
3. Profit
