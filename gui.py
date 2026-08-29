from tkinter import *
from tkinter import messagebox
from tkinter import filedialog
from tkinter import scrolledtext
import threading
import queue
import os
import sys
import re
import traceback

import songdb
import lr2config
import lr2tabledbgen as gen
import lr2folder
from settings import Settings
import parse


def parse_url_list(text: str) -> list:
    """Split pasted table URLs. Tolerates Python list syntax such as
    ["url1", 'url2', ...] as well as one URL per line."""
    urls = []
    for part in re.split(r"[\n,]+", text):
        part = part.strip().strip("[]\"' \t").strip()
        if part:
            urls.append(part)
    return urls


def center_window(win, parent):
    """Place a Toplevel centered over its parent window."""
    win.update_idletasks()
    px = parent.winfo_rootx()
    py = parent.winfo_rooty()
    pw = parent.winfo_width()
    ph = parent.winfo_height()
    ww = win.winfo_reqwidth()
    wh = win.winfo_reqheight()
    x = px + max(0, (pw - ww) // 2)
    y = py + max(0, (ph - wh) // 2)
    win.geometry("+%d+%d" % (x, y))

class App:
    def __init__(self, exe: str, settings: Settings):
        self.settings = settings
        self.exe = exe
        self.lr2dir = os.path.dirname(exe)
        self.busy = False
        self.msg_queue = queue.Queue()
        self.table_list = []
        self.table_meta = {}

        self.ui_top = Tk()
        self.ui_top.title("LR2TableDBGen")
        self.ui_top.minsize(480, 480)
        self.ui_label_table_name = None
        self.ui_label_table_url = None
        self.ui_label_table_symbol = None
        self.ui_label_table_count = None
        self.ui_label_table_time = None
        self.ui_table_list = None
        self.ui_log = None
        self.ui_btn_update_sel = None
        self.ui_btn_update_all = None
        self.ui_btn_add = None
        self.ui_btn_del = None
        self.ui_btn_clear = None
        self.ui_btn_settings = None

        self.build_ui()
        self.load_tables()
        self.refresh_table_list()
        self.ui_top.after(100, self.poll_queue)
        # make sure the tool window comes to front after the file dialog closes
        self.ui_top.lift()
        self.ui_top.focus_force()

    # ---------------------------------------------------------------
    # UI construction
    # ---------------------------------------------------------------

    def load_tables(self):
        """Read subscribed table list + metadata from song.db (not config.json)."""
        db = self.song_db_path()
        self.table_list = gen.readTableList(db)
        self.table_meta = gen.readTableMeta(db)

    def build_ui(self):
        frame_table_info = Frame(self.ui_top)
        self.ui_label_table_name = Label(frame_table_info, anchor='w', justify='left')
        self.ui_label_table_url = Label(frame_table_info, anchor='w', justify='left')
        self.ui_label_table_symbol = Label(frame_table_info, anchor='w', justify='left')
        self.ui_label_table_count = Label(frame_table_info, anchor='w', justify='left')
        self.ui_label_table_time = Label(frame_table_info, anchor='w', justify='left')
        self.ui_label_table_name.pack(fill=X)
        self.ui_label_table_url.pack(fill=X)
        self.ui_label_table_symbol.pack(fill=X)
        self.ui_label_table_count.pack(fill=X)
        self.ui_label_table_time.pack(fill=X)

        frame_bottom = Frame(self.ui_top)
        self.ui_table_list = Listbox(frame_bottom, width=30)
        frame_op = Frame(frame_bottom)
        self.ui_btn_update_sel = Button(frame_op, width=16, text="Update")
        self.ui_btn_update_all = Button(frame_op, width=16, text="Update All")
        self.ui_btn_settings = Button(frame_op, width=16, text="Settings")
        self.ui_btn_add = Button(frame_op, width=16, text="Add")
        self.ui_btn_del = Button(frame_op, width=16, text="Delete")
        self.ui_btn_clear = Button(frame_op, width=16, text="Clear")
        self.ui_btn_update_sel.pack(pady=2)
        self.ui_btn_update_all.pack(pady=2)
        self.ui_btn_settings.pack(pady=2)
        self.ui_btn_add.pack(pady=2)
        self.ui_btn_del.pack(pady=2)
        self.ui_btn_clear.pack(pady=2)
        self.ui_table_list.pack(side=LEFT, fill=BOTH, expand=1)
        Label(frame_bottom, width=1).pack(side=LEFT)
        frame_op.pack(side=LEFT, fill=NONE)

        frame_log = Frame(self.ui_top)
        self.ui_log = scrolledtext.ScrolledText(frame_log, height=8, state='disabled')
        self.ui_log.pack(fill=BOTH, expand=1)

        Label(self.ui_top).pack()
        frame_table_info.pack(fill=X, padx=20)
        Label(self.ui_top).pack()
        frame_bottom.pack(fill=BOTH, padx=20)
        Label(self.ui_top).pack()
        frame_log.pack(fill=BOTH, padx=20, pady=(0, 12), expand=1)

        self.ui_table_list.bind("<<ListboxSelect>>", self.on_table_list_select)
        # use command= so handlers fire on a complete click (press+release),
        # not on the initial button press
        self.ui_btn_update_sel.configure(command=self.on_update)
        self.ui_btn_update_all.configure(command=self.on_update_all)
        self.ui_btn_settings.configure(command=self.on_settings)
        self.ui_btn_add.configure(command=self.on_add)
        self.ui_btn_del.configure(command=self.on_delete)
        self.ui_btn_clear.configure(command=self.on_clear)

    def log(self, msg: str):
        self.ui_log.configure(state='normal')
        self.ui_log.insert(END, msg + "\n")
        self.ui_log.see(END)
        self.ui_log.configure(state='disabled')

    def log_from_thread(self, msg: str):
        # called from worker threads; safe via queue
        self.msg_queue.put(("log", msg))

    def poll_queue(self):
        try:
            while True:
                kind, payload = self.msg_queue.get_nowait()
                if kind == "log":
                    self.log(payload)
                elif kind == "done":
                    self.log(payload)
                    self.set_busy(False)
                    self.load_tables()
                    self.refresh_table_list()
                elif kind == "error":
                    self.log(payload)
                    self.set_busy(False)
                    messagebox.showerror(title="Error", message=payload)
        except queue.Empty:
            pass
        self.ui_top.after(100, self.poll_queue)

    def set_busy(self, busy: bool):
        self.busy = busy
        state = 'disabled' if busy else 'normal'
        for b in (self.ui_btn_update_sel, self.ui_btn_update_all, self.ui_btn_add,
                  self.ui_btn_del, self.ui_btn_clear, self.ui_btn_settings):
            b.configure(state=state)

    # ---------------------------------------------------------------
    # Table list handling
    # ---------------------------------------------------------------

    def refresh_table_list(self):
        self.ui_table_list.delete(0, END)
        for url in self.table_list:
            meta = self.table_meta.get(url, {})
            name = meta.get("name", "")
            if name:
                self.ui_table_list.insert(END, "%s  |  %s" % (name, url))
            else:
                self.ui_table_list.insert(END, url)
        self.update_selection(-1)

    def get_selected_url(self):
        sel = self.ui_table_list.curselection()
        if len(sel) == 0:
            return None
        return self.table_list[int(sel[0])]

    def update_selection(self, index):
        url = ""
        name = ""
        symbol = ""
        count = ""
        time = ""
        if index in range(0, len(self.table_list)):
            url = self.table_list[index]
            meta = self.table_meta.get(url, {})
            name = meta.get("name", "")
            symbol = meta.get("symbol", "")
            count = meta.get("count", "")
            time = meta.get("time", "")
        self.ui_label_table_name.configure(text="Table: %s" % name, anchor='w', justify='left')
        self.ui_label_table_url.configure(text="Url: %s" % url)
        self.ui_label_table_symbol.configure(text="Symbol: %s" % symbol)
        self.ui_label_table_count.configure(text="Count: %s" % count)
        self.ui_label_table_time.configure(text="Last update time: %s" % time)

    def on_table_list_select(self, evt):
        w = evt.widget
        index = int(w.curselection()[0])
        self.update_selection(index)

    def save_settings(self):
        try:
            self.settings.save()
        except Exception as e:
            self.log("Save config failed: %s" % e)
            traceback.print_exc()

    # ---------------------------------------------------------------
    # Actions
    # ---------------------------------------------------------------

    def on_update(self, evt=None):
        url = self.get_selected_url()
        if url is None:
            messagebox.showwarning(title="Warning", message="Select a table first")
            return
        self.start_update([url])

    def on_update_all(self, evt=None):
        if len(self.table_list) == 0:
            messagebox.showwarning(title="Warning", message="Table list is empty")
            return
        self.start_update(list(self.table_list))

    def start_update(self, urls):
        if self.busy:
            return
        if not os.path.exists(self.song_db_path()):
            messagebox.showerror(title="Error",
                                 message="song.db not found at %s\nRun LR2 and load songs first." % self.song_db_path())
            return
        self.set_busy(True)
        self.log("=" * 50)
        self.log("Updating %d table(s)..." % len(urls))
        worker = threading.Thread(target=self.update_worker, args=(urls,), daemon=True)
        worker.start()

    def song_db_path(self):
        return os.path.normpath(songdb.songdb_path)

    def bmstable_dir(self):
        return os.path.join(self.lr2dir, "LR2files", "CustomFolder", "BMSTABLE")

    def bmstable_rel(self):
        return os.path.relpath(self.bmstable_dir(), self.lr2dir).replace("/", "\\") + "\\"

    def update_worker(self, urls):
        try:
            proxy = self.build_proxy()
            downloaded = []
            failed = []
            for url in urls:
                table = gen.getTable(url, proxy, onProgress=self.log_from_thread)
                if len(table) > 0:
                    gen.saveTableCache(table)
                    downloaded.append(table)
                else:
                    failed.append(url)
            if len(failed) > 0:
                self.msg_queue.put(("log", "Failed: %s" % ", ".join(failed)))
            if len(downloaded) == 0:
                self.msg_queue.put(("error", "No table downloaded successfully"))
                return
            # merge cached tables (except the ones just downloaded) so a
            # single-table update does not wipe others from song.db.
            # Only still-subscribed tables are kept — deleted ones are dropped.
            downloaded_urls = {d["url"] for d in downloaded}
            subscribed = set(gen.readTableList(self.song_db_path()))
            cached = [t for t in gen.loadAllCache()
                      if t["url"] in subscribed and t["url"] not in downloaded_urls]
            tables = cached + downloaded
            count = gen.writeDatabase(tables, self.song_db_path(), self.bmstable_dir(),
                                      onProgress=self.log_from_thread)
            if count > 0:
                # register the BMSTABLE folder in LR2's jukebox automatically
                try:
                    lr2folder.writeFolderRecords(self.song_db_path(), self.bmstable_dir(),
                                                 self.lr2dir, onProgress=self.log_from_thread)
                except Exception as e:
                    self.log_from_thread("Jukebox folder table update failed: %s" % e)
                    traceback.print_exc()
                try:
                    if lr2folder.updateJukeboxXml(lr2config.lr2config_path, self.bmstable_rel()):
                        self.log_from_thread("Added BMSTABLE to jukebox config: %s" % self.bmstable_rel())
                except Exception as e:
                    self.log_from_thread("Jukebox config update failed: %s" % e)
                    traceback.print_exc()
                self.msg_queue.put(("done", "Finished. Added %d table(s) to song.db and registered BMSTABLE in the jukebox."
                                    % count))
            else:
                self.msg_queue.put(("error", "writeDatabase returned 0 tables"))
        except Exception as e:
            self.log_from_thread("Worker error: %s" % e)
            traceback.print_exc()
            self.msg_queue.put(("error", "Update failed: %s" % e))

    def build_proxy(self):
        proxy = {}
        if len(self.settings.proxyHttp) > 0:
            proxy['http'] = self.settings.proxyHttp
        if len(self.settings.proxyHttps) > 0:
            proxy['https'] = self.settings.proxyHttps
        return proxy

    def on_add(self, evt=None):
        t = Toplevel(self.ui_top)
        t.wm_title("Add Tables")
        uif = Frame(t)
        Label(uif, text="Table URLs (one per line; Python list syntax is fine):",
              anchor='w').grid(row=0, column=0, columnspan=2, sticky='w')
        ui_input = scrolledtext.ScrolledText(uif, width=64, height=10)
        ui_input.grid(row=1, column=0, columnspan=2, pady=4)
        Label(uif, text='Example: ["https://stellabms.xyz/st/table_rec.html", "https://..."]',
              fg='gray', anchor='w').grid(row=2, column=0, columnspan=2, sticky='w')
        ui_btn_ok = Button(uif, text="Add", width=12)
        ui_btn_ok.grid(row=3, column=1, sticky='e', pady=6)
        uif.pack(padx=16, pady=12)
        center_window(t, self.ui_top)

        def on_ok(evt=None):
            urls = parse_url_list(ui_input.get("1.0", END))
            if len(urls) == 0:
                messagebox.showwarning(title="Warning", message="No URL found")
                return
            if not os.path.exists(self.song_db_path()):
                messagebox.showerror(title="Error",
                                     message="song.db not found at %s\nRun LR2 and load songs first." % self.song_db_path())
                return
            added = []
            skipped = []
            for url in urls:
                if url in self.table_list:
                    skipped.append(url)
                else:
                    gen.addTable(self.song_db_path(), url)
                    added.append(url)
            self.load_tables()
            self.refresh_table_list()
            msg = "Added %d table(s)." % len(added)
            if len(skipped) > 0:
                msg += "\nSkipped %d already in the list." % len(skipped)
            t.destroy()

        ui_btn_ok.configure(command=on_ok)
        ui_input.focus_set()

    def on_delete(self, evt=None):
        url = self.get_selected_url()
        if url is None:
            messagebox.showwarning(title="Warning", message="Select a table first")
            return
        if messagebox.askyesno(title="Delete", message="Remove %s from the list?" % url):
            # remember its hash so we can remove the matching folder rows too
            table_hash = self.table_meta.get(url, {}).get("hash", "")
            gen.removeTable(self.song_db_path(), url)
            try:
                if table_hash:
                    n = lr2folder.removeTableFolderRows(self.song_db_path(), self.bmstable_rel(), table_hash)
                    if n > 0:
                        self.log("Removed %d jukebox folder row(s) for deleted table" % n)
            except Exception as e:
                self.log("Failed to clean folder rows: %s" % e)
                traceback.print_exc()
            self.load_tables()
            self.refresh_table_list()

    def on_clear(self, evt=None):
        if len(self.table_list) == 0:
            return
        if messagebox.askyesno(title="Clear", message="Remove ALL tables from the list?"):
            gen.clearTables(self.song_db_path())
            try:
                n = lr2folder.removeAllFolderRows(self.song_db_path(), self.bmstable_rel())
                if n > 0:
                    self.log("Removed %d jukebox folder row(s)" % n)
            except Exception as e:
                self.log("Failed to clean folder rows: %s" % e)
                traceback.print_exc()
            self.load_tables()
            self.refresh_table_list()

    def on_settings(self, evt=None):
        t = Toplevel(self.ui_top)
        t.wm_title("Settings")
        uif_settings = Frame(t)
        ui_input_proxyHttp = Entry(uif_settings)
        ui_input_proxyHttps = Entry(uif_settings)
        ui_btn_save = Button(uif_settings, text="Save", width=16)
        Label(uif_settings, text="Proxy").grid(row=0)
        Label(uif_settings, text="HTTP").grid(row=1, column=0)
        ui_input_proxyHttp.grid(row=1, column=1, columnspan=2)
        Label(uif_settings, text="HTTPS").grid(row=2, column=0)
        ui_input_proxyHttps.grid(row=2, column=1, columnspan=2)
        Label(uif_settings, text="LR2 path").grid(row=3, column=0)
        Label(uif_settings, text=self.lr2dir, fg='gray').grid(row=3, column=1, columnspan=2, sticky='w')
        Label(uif_settings).grid(row=4)
        ui_btn_save.grid(row=5, column=1)
        uif_settings.pack(padx=20, pady=20)
        center_window(t, self.ui_top)

        ui_input_proxyHttp.insert(0, self.settings.proxyHttp)
        ui_input_proxyHttps.insert(0, self.settings.proxyHttps)

        def on_save(evt=None):
            proxyHttp = str(ui_input_proxyHttp.get()).strip()
            proxyHttps = str(ui_input_proxyHttps.get()).strip()
            if (len(proxyHttp) > 0 and proxyHttp[0:4].casefold() != "http" or
                len(proxyHttps) > 0 and proxyHttps[0:4].casefold() != "http"):
                messagebox.showwarning(title="Warning",
                                       message='It seems like your proxy do not match HTTP/HTTPS proxy URL scheme.\nYour settings may not work.')
            self.settings.proxyHttp = proxyHttp
            self.settings.proxyHttps = proxyHttps
            try:
                self.save_settings()
            except Exception:
                messagebox.showerror(title="Error", message='Save failed')
                return
            t.destroy()

        ui_btn_save.configure(command=on_save)

    def run(self):
        self.ui_top.mainloop()


def main():
    exe = ""
    if len(sys.argv) == 1:
        exe = str(filedialog.askopenfilename(title="Select LR2.exe or its variants", defaultextension='.exe'))
        if len(exe) == 0:
            # user cancelled the dialog; just quit silently
            sys.exit(0)
    else:
        exe = sys.argv[1]

    exe_cfg = ""
    exe_db = ""
    try:
        with open(exe, mode='rb') as f:
            b = f.read()
            lr2dir = os.path.dirname(exe)
            # NOTE: read the fixed-length strings stored inside the exe.
            # The original code wrote b[0xa9a40:0x1a] which is an empty slice
            # (0x1a < 0xa9a40) and silently broke path resolution.
            exe_cfg = lr2dir + "/" + str(b[0xa9a40:0xa9a40 + 0x1a], encoding="shiftjis")
            exe_db = lr2dir + "/" + str(b[0xa94b0:0xa94b0 + 0x19], encoding="shiftjis")
    except Exception as e:
        print(e)
        traceback.print_exc()

    if not os.path.exists(exe_cfg) or not os.path.exists(exe_db):
        messagebox.showerror(title="Error", message='Could not get mandatory paths from this executable')
        sys.exit(1)

    lr2config.lr2config_path = os.path.normpath(exe_cfg)
    songdb.songdb_path = os.path.normpath(exe_db)

    s = Settings()
    s.load()
    if len(s.lr2path) == 0:
        s.lr2path = os.path.dirname(exe)
        s.save()

    # migrate legacy tableList from old config.json into song.db once
    db_path = os.path.normpath(songdb.songdb_path)
    if len(s.tableList) > 0:
        if os.path.exists(db_path):
            gen.migrateLegacyTableList(db_path, s.tableList)
            s.tableList = []
            s.save()
        else:
            # db not ready yet; keep legacy list in memory so App can show it
            pass

    app = App(exe, s)
    app.run()


if __name__ == "__main__":
    main()
