from tkinter import *
from tkinter import messagebox
from tkinter import filedialog
import songdb
import lr2config
from settings import Settings
import parse
import os
import sys
import traceback

table_list = [
    "aaaa",
    "bbbb"
]

ui_top = None
ui_label_table_name = None
ui_label_table_url = None
ui_label_table_symbol = None
ui_label_table_count = None
ui_label_table_time = None
ui_table_list = None

def update_ui_table_list():
    global table_list
    global ui_table_list
    for table in table_list:
        ui_table_list.insert(65535, table)

def update_ui_selection(index):
    global ui_label_table_name
    global ui_label_table_url
    global ui_label_table_symbol
    global ui_label_table_count
    global ui_label_table_time
    name = ""
    url = ""
    symbol = ""
    count = ""
    time = ""
    if index in range(0, len(table_list)):
        name = str(index)
    ui_label_table_name.configure(text="Table: %s" % name, anchor='w', justify='left')
    ui_label_table_url.configure(text="Url: %s" % url)
    ui_label_table_symbol.configure(text="Symbol: %s" % symbol)
    ui_label_table_count.configure(text="Count: %s" % count)
    ui_label_table_time.configure(text="Last update time: %s" % time)


def onTableListSelect(evt):
    w = evt.widget
    index = int(w.curselection()[0])
    update_ui_selection(index)


def onUpdate(evt):
    pass
    

def onUpdateAll(evt):
    global ui_table_list
    pass
    

def onSettings(evt):
    t = Toplevel(ui_top)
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
    Label(uif_settings).grid(row=3)
    ui_btn_save.grid(row=4, column=1)
    uif_settings.pack(padx=20, pady=20)

    # read settings
    try:
        s = Settings()
        s.load()
        ui_input_proxyHttp.configure(textvariable=s.proxyHttp)
        ui_input_proxyHttps.configure(textvariable=s.proxyHttps)
    except:
        pass

    def onSave(evt):
        proxyHttp = str(ui_input_proxyHttp.get())
        proxyHttps = str(ui_input_proxyHttps.get())
        if (len(proxyHttp) > 0 and proxyHttp[0:4].casefold() != "http" or 
            len(proxyHttps) > 0 and proxyHttps[0:4].casefold() != "http"):
            messagebox.showwarning(title="Warning", message='It seems like your proxy do not match HTTP/HTTPS proxy URL scheme.\nYour settings may not work.')
        try:
            s = Settings()
            s.proxyHttp = proxyHttp
            s.proxyHttps = proxyHttps
            s.save()
        except:
            messagebox.showerror(title="Error", message='Save failed')
        t.destroy()
    ui_btn_save.bind("<ButtonPress>", onSave)
    

def onAdd(evt):
    pass
    

def onDelete(evt):
    pass
    

def onClear(evt):
    pass
    

def main():
    exe = ""
    if len(sys.argv) == 1:
        exe = str(filedialog.askopenfilename(title="Select LR2.exe or its variants", defaultextension='.exe'))
    else:
        exe = sys.argv[1]
        
    exe_cfg = ""
    exe_db = ""
    try:
        with open(exe, mode='rb') as f:
            b = f.read()
            lr2dir = os.path.dirname(exe)
            exe_cfg = lr2dir + "/" + str(b[0xa9a40:0x1a], encoding="shiftjis")
            exe_db = lr2dir + "/" + str(b[0xa94b0:0x19], encoding="shiftjis")
            print(exe_cfg)
            print(exe_db)
    except Exception as e:
        print(e)
        traceback.print_exc()
        pass
    if not os.path.exists(exe_cfg) or not os.path.exists(exe_db):
        messagebox.showerror(title="Error", message='Could not get mandatory paths from this executable')
        exit(1)
    
    lr2config.lr2config_path = os.path.normpath(exe_cfg)
    songdb.songdb_path = os.path.normpath(exe_db)
    
    # TODO clear old entries
    # TODO load tables

    global ui_top
    ui_top = Tk()
    ui_top.minsize(400, 340)
    ui_top.maxsize(0, 340)

    # ==================================
    #  Table: 
    #  Url: 
    #  Symbol: 
    #  Count: 
    #  Last update time: 
    #  -----------------  [ Update Sel ]
    #  |               |  [ Update All ]
    #  |               |  [ Settings ]
    #  |               |  [ Add ]
    #  |               |  [ Del ]
    #  -----------------  [ Clear ]
    # ==================================

    global ui_label_table_name
    global ui_label_table_url
    global ui_label_table_symbol
    global ui_label_table_count
    global ui_label_table_time
    global ui_table_list

    frame_table_info = Frame(ui_top)
    ui_label_table_name = Label(frame_table_info, anchor='w', justify='left')
    ui_label_table_url = Label(frame_table_info, anchor='w', justify='left')
    ui_label_table_symbol = Label(frame_table_info, anchor='w', justify='left')
    ui_label_table_count = Label(frame_table_info, anchor='w', justify='left')
    ui_label_table_time = Label(frame_table_info, anchor='w', justify='left')
    ui_label_table_name.pack(fill=X)
    ui_label_table_url.pack(fill=X)
    ui_label_table_symbol.pack(fill=X)
    ui_label_table_count.pack(fill=X)
    ui_label_table_time.pack(fill=X)

    frame_bottom = Frame(ui_top)
    ui_table_list = Listbox(frame_bottom, width=30)
    frame_op = Frame(frame_bottom)
    ui_btn_update_sel = Button(frame_op, width=16, text="Update")
    ui_btn_update_all = Button(frame_op, width=16, text="Update All")
    ui_btn_settings = Button(frame_op, width=16, text="Settings")
    ui_btn_add = Button(frame_op, width=16, text="Add")
    ui_btn_del = Button(frame_op, width=16, text="Delete")
    ui_btn_clear = Button(frame_op, width=16, text="Clear")
    ui_btn_update_sel.pack(pady=2)
    ui_btn_update_all.pack(pady=2)
    ui_btn_settings.pack(pady=2)
    ui_btn_add.pack(pady=2)
    ui_btn_del.pack(pady=2)
    ui_btn_clear.pack(pady=2)
    ui_table_list.pack(side=LEFT, fill=BOTH, expand=1)
    Label(frame_bottom, width=1).pack(side=LEFT)
    frame_op.pack(side=LEFT, fill=NONE)

    Label(ui_top).pack()
    frame_table_info.pack(fill=X, padx=20)
    Label(ui_top).pack()
    frame_bottom.pack(fill=BOTH, padx=20)
    Label(ui_top).pack()
    

    # initialize data
    update_ui_table_list()
    update_ui_selection(-1)

    # https://www.tcl.tk/man/tcl8.5/TkCmd/event.htm#M41
    ui_table_list.bind("<<ListboxSelect>>", onTableListSelect)
    ui_btn_update_sel.bind("<ButtonPress>", onUpdate)
    ui_btn_update_all.bind("<ButtonPress>", onUpdateAll)
    ui_btn_settings.bind("<ButtonPress>", onSettings)
    ui_btn_add.bind("<ButtonPress>", onAdd)
    ui_btn_del.bind("<ButtonPress>", onDelete)
    ui_btn_clear.bind("<ButtonPress>", onClear)

    ui_top.mainloop()

if __name__ == "__main__":
    main()