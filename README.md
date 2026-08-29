# LR2TableDBGen

Generate LR2 (Lunatic Rave 2) table folders from bmstable websites.

## GUI Usage

1. Run `python gui.py`
2. Select `LR2.exe` (or its variants) — the app reads `song.db` and config paths from the executable
3. Use **Add** to add table URLs (e.g. `https://stellabms.xyz/st/table_rec.html`)
4. **Update** refreshes the selected table, **Update All** refreshes every table
5. Downloaded tables are cached locally (`tablecache/`) so a single-table update
   does not wipe other tables from `song.db`
6. Inside LR2 Jukebox, **DELETE** AND ADD *LR2files\CustomFolder\BMSTABLE* folder
7. Profit

Settings (HTTP/HTTPS proxy) are stored in `config.json`.

## CLI Usage

`python lr2tabledbgen.py` — same job without the GUI; reads settings from `config.json`.

1. Modify variables (PROXY, TABLE_LIST, LR2PATH) in lr2tabledbgen.py — or fill `config.json` via the GUI
2. Run script
3. Inside LR2 Jukebox, **DELETE** AND ADD *LR2files\CustomFolder\BMSTABLE* folder
4. Profit
