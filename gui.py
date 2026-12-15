"""GUI DAFFIYANET dark. CustomTkinter bila ada, fallback Tkinter."""
import threading, pathlib
try:
    import customtkinter as ctk
    HAS_CTK=True
except Exception:
    ctk=None; HAS_CTK=False
import tkinter as tk
from tkinter import filedialog, messagebox

from logger import get_logger
from telnet_client import TelnetClient, TelnetError
from fiberhome import tcp_open, parse_banner, detect_mac
from preconfig import UNLOCK_ENABLED, UNLOCK_REASON
import backup as backup_mod
from engine import DryRunEngine
from analyzer import analyze_config, compare_configs, inspect_firmware
from compat import load_profiles
from inspector import inspect_cli, analyze_help_text
from executor import run_unlock_executor
from network import (METHOD_LABEL, check_connectivity, choose_interface,
                     detect_interfaces)
import json as _json

BG="#070d1a"; CARD="#101a2e"; CARD2="#16233c"; BORDER="#22365c"
ACCENT="#00c2ff"; GREEN="#00d084"; VIOLET="#7c5cff"; AMBER="#ffb020"
TEXT="#eef4ff"; MUTED="#8fa3c4"; FONT="Segoe UI"

class App:
    def __init__(self, root):
        self.root=root
        self.client=None
        self.engine=DryRunEngine()
        self.dash={}
        self.logger=get_logger(callback=self._log_line)
        root.title("DAFFIYANET FiberHome Unlocker")
        root.geometry("1180x1100")
        root.minsize(1040,980)
        root.configure(bg=BG)
        self._build()
        self._log("Aplikasi siap. " + UNLOCK_REASON)
    def _card(self,parent,title):
        outer=tk.Frame(parent,bg=BORDER); outer.pack(fill="x",padx=22,pady=5)
        inner=tk.Frame(outer,bg=CARD); inner.pack(fill="x",padx=1,pady=1)
        tk.Label(inner,text=title,font=(FONT,10,"bold"),bg=CARD,fg=ACCENT).pack(anchor="w",padx=18,pady=(9,2))
        return inner
    def _build(self):
        header=tk.Frame(self.root,bg="#0a1730"); header.pack(fill="x")
        tk.Frame(header,bg=ACCENT,height=4).pack(fill="x")
        h=tk.Frame(header,bg="#0a1730"); h.pack(fill="x",padx=26,pady=11)
        logo=tk.Label(h,text=" D ",font=(FONT,24,"bold"),bg=ACCENT,fg="#04121f",padx=10,pady=4)
        logo.pack(side="left",padx=(0,16))
        box=tk.Frame(h,bg="#0a1730"); box.pack(side="left")
        tk.Label(box,text="DAFFIYANET",font=(FONT,27,"bold"),bg="#0a1730",fg=TEXT).pack(anchor="w")
        tk.Label(box,text="FiberHome Unlocker \u2014 versi aman  \u00b7  HG6145D2 / F1 / X6",font=(FONT,11),bg="#0a1730",fg=MUTED).pack(anchor="w")
        tk.Label(h,text="\u25cf  NEEDS_VALIDATION",font=(FONT,10,"bold"),bg="#2a2107",fg=AMBER,padx=12,pady=7).pack(side="right")
        form=self._card(self.root,"KONEKSI ONT")
        grid=tk.Frame(form,bg=CARD); grid.pack(fill="x",padx=18,pady=6)
        grid.columnconfigure(1,weight=1); grid.columnconfigure(3,weight=1)
        self.ip=self._field(grid,"IP Address","192.168.1.1",0,0)
        self.mac=self._field(grid,"MAC Address","",0,2)
        self.user=self._field(grid,"Username","",1,0)
        self.pw=self._field(grid,"Password","",1,2,show="*")
        method_row=tk.Frame(form,bg=CARD); method_row.pack(fill="x",padx=18,pady=(2,10))
        tk.Label(method_row,text="Metode koneksi",font=(FONT,10,"bold"),bg=CARD,fg=TEXT).pack(side="left",padx=(0,12))
        self.method=tk.StringVar(value="lan")
        for value,label in (("lan","LAN (Ethernet)"),("wireless","WIRELESS (Wi-Fi)")):
            tk.Radiobutton(method_row,text=label,value=value,variable=self.method,
                           font=(FONT,10,"bold"),bg=CARD2,fg=TEXT,selectcolor=ACCENT,
                           activebackground=CARD2,activeforeground=TEXT,indicatoron=0,
                           relief="flat",padx=16,pady=8,command=self.on_method_change).pack(side="left",padx=4)
        self._btn(method_row,"DETEKSI INTERFACE",self.on_detect_interfaces,ACCENT)
        actions=self._card(self.root,"AKSI")
        btns=tk.Frame(actions,bg=CARD); btns.pack(fill="x",padx=18,pady=(2,6))
        self._btn(btns,"CONNECT",self.on_connect,GREEN)
        self._btn(btns,"DETECT DEVICE",self.on_detect,ACCENT)
        self._btn(btns,"BACKUP CONFIG",self.on_backup,VIOLET)
        self._btn(btns,"RESTORE CONFIG",self.on_restore,VIOLET)
        self._btn(btns,"UNLOCK IDN_XL",self.on_unlock,AMBER,"#241a00")
        self._btn(btns,"SIMULASI UNLOCK (dry-run)",self.on_simulate,"#33456b")
        tk.Label(actions,text="\u26a0  "+UNLOCK_REASON,font=(FONT,9),bg="#1d1808",fg="#ffd166",
                 wraplength=1060,justify="left",padx=12,pady=8).pack(fill="x",padx=18,pady=(2,10))
        dash_card=self._card(self.root,"DASHBOARD PERANGKAT")
        dash=tk.Frame(dash_card,bg=CARD); dash.pack(fill="x",padx=18,pady=(2,10))
        dash.columnconfigure(1,weight=1); dash.columnconfigure(3,weight=1)
        items=[("telnet","Status Telnet"),("model","Model ONT"),("firmware","Firmware"),
               ("preconfig","Preconfig saat ini"),("target","Target"),("compat","Kompatibilitas"),
               ("backup","Status backup"),("progress","Progres unlock"),("mac","MAC ONT"),
               ("mac6","MAC 6 digit terakhir"),("method","Metode koneksi"),("interface","Interface"),
               ("ip_komputer","IP komputer"),("ip_ont","IP ONT"),("konektivitas","Konektivitas ONT")]
        for i,(key,label) in enumerate(items):
            r,c=divmod(i,2)
            tk.Label(dash,text=label,font=(FONT,9),bg=CARD,fg=MUTED,anchor="w").grid(row=r,column=c*2,sticky="w",padx=(0,10),pady=3)
            val=tk.Label(dash,text="-",font=(FONT,10,"bold"),bg=CARD2,fg=TEXT,anchor="w",padx=10,pady=3)
            val.grid(row=r,column=c*2+1,sticky="ew",padx=(0,18),pady=3)
            self.dash[key]=val
        self.dash["target"].config(text="IDN_XL (NEEDS_VALIDATION)",fg=AMBER)
        tools=self._card(self.root,"ANALISIS & INSPECTOR")
        btns2=tk.Frame(tools,bg=CARD); btns2.pack(fill="x",padx=18,pady=(2,4))
        self._btn(btns2,"CONFIG ANALYZER",self.on_analyze,"#14532d")
        self._btn(btns2,"PRECONFIG DETECTOR",self.on_analyze,"#14532d")
        self._btn(btns2,"CONFIG COMPARATOR",self.on_compare,"#14532d")
        self._btn(btns2,"FIRMWARE INSPECTOR",self.on_inspect,"#3b2a6b")
        btns3=tk.Frame(tools,bg=CARD); btns3.pack(fill="x",padx=18,pady=(0,10))
        self._btn(btns3,"COMPATIBILITY DB / IDN_XL PROFILE",self.on_profiles,"#3b2a6b")
        self._btn(btns3,"TELNET COMMAND INSPECTOR",self.on_inspect_cli,ACCENT)
        self._btn(btns3,"ANALISIS HELP OFFLINE",self.on_inspect_offline,"#33456b")
        self.status=tk.Label(self.root,text="Status: belum terhubung",font=(FONT,10,"bold"),bg=BG,fg=MUTED)
        self.status.pack(padx=26,pady=(6,0),anchor="w")
        log_outer=tk.Frame(self.root,bg=BORDER); log_outer.pack(fill="both",expand=True,padx=22,pady=(6,18))
        self.log=tk.Text(log_outer,bg="#040a14",fg="#5eeaa0",height=7,font=("Consolas",10),
                         relief="flat",insertbackground=TEXT,padx=12,pady=10)
        self.log.pack(fill="both",expand=True,padx=1,pady=1)
    def _field(self,parent,label,default,row=0,col=0,show=None):
        tk.Label(parent,text=label,font=(FONT,10,"bold"),bg=CARD,fg=MUTED,anchor="w").grid(row=row,column=col,sticky="w",padx=(0,10),pady=6)
        e=tk.Entry(parent,show=show,font=(FONT,11),bg="#0a1426",fg=TEXT,insertbackground=ACCENT,
                   relief="flat",highlightthickness=1,highlightbackground=BORDER,highlightcolor=ACCENT)
        e.insert(0,default); e.grid(row=row,column=col+1,sticky="ew",padx=(0,22),pady=6,ipady=6)
        return e
    def _btn(self,parent,text,cmd,color=ACCENT,fg="white"):
        b=tk.Button(parent,text=text,command=cmd,bg=color,fg=fg,relief="flat",borderwidth=0,
                    padx=15,pady=8,font=(FONT,10,"bold"),activebackground=color,activeforeground=fg,cursor="hand2")
        b.pack(side="left",padx=4,pady=3); return b
    def _log_line(self,line):
        self.root.after(0,lambda: (self.log.insert("end",line+"\n"), self.log.see("end")))
    def _log(self,msg): self.logger.info(msg)
    def _set_status(self,s):
        self.root.after(0,lambda: self.status.config(text="Status: "+s))
    def _run(self,fn):
        threading.Thread(target=fn,daemon=True).start()
    def on_connect(self):
        ip=self.ip.get().strip(); user=self.user.get(); pw=self.pw.get()
        self.logger._redact.add_secret(pw)
        def work():
            self._set_status("menghubungi "+ip+":23 ...")
            if not tcp_open(ip,23):
                self._log(f"Port 23 di {ip} tertutup/tidak menjawab.")
                self._set_status("Telnet tertutup"); self._set_dash("telnet","tertutup"); return
            self._log(f"Port 23 di {ip} terbuka.")
            try:
                self.client=TelnetClient(ip)
                banner=self.client.connect()
                self._log("Banner: "+(banner.strip() or "(kosong)"))
                resp=self.client.login(user,pw)
                self._log("Respons login: "+(resp or "(kosong)"))
                self._set_status("terhubung (cek respons login di log)"); self._set_dash("telnet","terhubung")
            except TelnetError as e:
                self._log(str(e)); self._set_status("gagal terhubung")
            finally:
                self.root.after(0,lambda: self.pw.delete(0,"end"))
        self._run(work)
    def on_detect(self):
        ip=self.ip.get().strip()
        def work():
            self._set_status("deteksi "+ip+" ...")
            open23=tcp_open(ip,23); open80=tcp_open(ip,80)
            self._log(f"TCP 23 Telnet: {'terbuka' if open23 else 'tertutup'}")
            self._log(f"TCP 80 Web UI: {'terbuka' if open80 else 'tertutup'}")
            # Deteksi MAC dari ARP sistem sebelum Telnet; informasi saja,
            # bukan password. Login tetap kredensial pengguna.
            mac_info=detect_mac(ip)
            if mac_info["mac"]:
                self._log(f"MAC ONT (ARP): {mac_info['mac']} | 6 digit terakhir: {mac_info['mac_6_digit_terakhir']}")
                self._set_dash("mac",mac_info["mac"])
                self._set_dash("mac6",mac_info["mac_6_digit_terakhir"])
                self.root.after(0,lambda m=mac_info["mac"]: (self.mac.delete(0,"end"), self.mac.insert(0,m)))
            else:
                self._log("MAC ONT: belum terbaca dari ARP. "+mac_info["catatan"])
                self._set_dash("mac","belum terbaca dari ARP")
                self._set_dash("mac6","-")
            banner=self.client.banner if self.client else ""
            info=parse_banner(banner)
            self._log(f"Model terdeteksi: {info['model_terdeteksi'] or 'tidak terbukti dari banner'}")
            self._log(f"Firmware terdeteksi: {info['firmware_terdeteksi'] or 'tidak terbukti dari banner'}")
            self._set_status("deteksi selesai")
        self._run(work)
    def _set_dash(self,key,value):
        self.root.after(0,lambda: self.dash[key].config(text=str(value)))
    def on_simulate(self):
        banner=self.client.banner if self.client else ""
        def work():
            self._set_dash("progress","simulasi berjalan...")
            result=self.engine.run(banner,confirm=True)
            d=result["terdeteksi"]
            self._set_dash("model",d["model_terdeteksi"] or "tidak terbukti")
            self._set_dash("firmware",d["firmware_terdeteksi"] or "tidak terbukti")
            self._set_dash("preconfig",d["preconfig_terdeteksi"] or "tidak terbukti")
            self._set_dash("compat",result["kompatibilitas"]["status"])
            self._set_dash("backup",result["backup"] or "belum ada")
            self._set_dash("progress",result["status"]+" (tidak ada perintah dikirim)")
            for step in result["langkah"]:
                self._log(f"[simulasi] {step['langkah']}: {step['status']} {step['detail']}")
            self._log("Riwayat operasi: "+" | ".join(self.engine.history[-8:]))
        self._run(work)
    def _read_file(self,title):
        src=filedialog.askopenfilename(title=title)
        return pathlib.Path(src).read_bytes() if src else None
    def on_analyze(self):
        data=self._read_file("Pilih file config FiberHome (usrconfig)")
        if data is None: return
        def work():
            try:
                r=analyze_config(data)
                self._log("[CONFIG ANALYZER] "+_json.dumps(r,indent=1,ensure_ascii=False))
                self._set_dash("preconfig",", ".join(r["preconfig"]["parameter_ditemukan"]) or "tidak terbaca")
                self._set_dash("compat",r["preconfig"]["status_idn_xl"])
            except Exception as e:
                self._log("[CONFIG ANALYZER] Gagal: "+str(e))
        self._run(work)
    def on_compare(self):
        a=self._read_file("Config SEBELUM")
        if a is None: return
        b=self._read_file("Config SESUDAH")
        if b is None: return
        def work():
            try:
                self._log("[CONFIG COMPARATOR] "+_json.dumps(compare_configs(a,b),indent=1,ensure_ascii=False))
            except Exception as e:
                self._log("[CONFIG COMPARATOR] Gagal: "+str(e))
        self._run(work)
    def on_inspect(self):
        data=self._read_file("Pilih file firmware/binary")
        if data is None: return
        def work():
            r=inspect_firmware(data)
            self._log("[FIRMWARE INSPECTOR] "+_json.dumps(r,indent=1,ensure_ascii=False))
            if r["model_ditemukan"]: self._set_dash("model",", ".join(r["model_ditemukan"]))
            if r["versi_rp_ditemukan"]: self._set_dash("firmware",", ".join(r["versi_rp_ditemukan"]))
        self._run(work)
    def on_profiles(self):
        for prof in load_profiles():
            self._log("[PROFILE] {model} {fw} hardware={hw} IDN_XL={st} uji={uji}".format(
                model=prof["model"],fw=prof["firmware_version"] or "-",
                hw=prof["hardware_version"] or "-",st=prof["dukungan_idn_xl"],
                uji=prof["status_pengujian"]))

    def on_inspect_cli(self):
        if not self.client or not self.client.is_connected:
            messagebox.showwarning("Inspector","CONNECT dan login dulu dengan akun sah.")
            return
        def work():
            try:
                r=inspect_cli(self.client)
                self._log("[TELNET COMMAND INSPECTOR] perintah dikirim: "+", ".join(r["perintah_dikirim"]))
                for cmd,out in r["output_mentah"].items():
                    self._log(f"--- output '{cmd}' ---\n"+(out.strip() or "(tidak ada respons)"))
                self._log("[ANALISIS] "+_json.dumps({k:v for k,v in r.items() if k!="output_mentah"},indent=1,ensure_ascii=False))
                if r["model_di_output"]: self._set_dash("model",", ".join(r["model_di_output"]))
                if r["firmware_di_output"]: self._set_dash("firmware",", ".join(r["firmware_di_output"]))
            except Exception as e:
                self._log("[TELNET COMMAND INSPECTOR] Gagal: "+str(e))
        self._run(work)
    def on_inspect_offline(self):
        src=filedialog.askopenfilename(title="Pilih file teks output help Telnet")
        if not src: return
        text=pathlib.Path(src).read_text(errors="replace")
        r=analyze_help_text(text)
        self._log("[ANALISIS HELP OFFLINE] "+_json.dumps(r,indent=1,ensure_ascii=False))
    def on_method_change(self):
        method=self.method.get()
        self._set_dash("method",METHOD_LABEL[method])
        self._log("[METODE KONEKSI] Dipilih: "+METHOD_LABEL[method]+
                  ". Interface itu yang diprioritaskan; konfigurasi "
                  "jaringan komputer tidak diubah.")
        self.on_detect_interfaces()
    def on_detect_interfaces(self):
        method=self.method.get(); ip=self.ip.get().strip()
        def work():
            self._set_status("deteksi interface "+METHOD_LABEL[method]+" ...")
            self._set_dash("method",METHOD_LABEL[method])
            self._set_dash("ip_ont",ip)
            ifaces=detect_interfaces()
            if not ifaces:
                self._log("[INTERFACE] Tidak ada interface terbaca dari sistem.")
            for iface in ifaces:
                self._log("[INTERFACE] %s [%s] %s IP komputer=%s" % (
                    iface["name"],iface["kind"],
                    "AKTIF" if iface["active"] else "tidak aktif",
                    ", ".join(iface["ipv4"]) or "-"))
            pilihan=choose_interface(ifaces,method,ont_ip=ip)
            chosen=pilihan["interface"]
            self._set_dash("interface",
                           chosen["name"] if chosen else "tidak ada aktif")
            self._set_dash("ip_komputer",pilihan["ip_komputer"] or "-")
            self._log("[INTERFACE] Terpilih untuk %s: %s, IP komputer=%s, "
                      "IP ONT=%s. %s" % (
                          METHOD_LABEL[method],
                          chosen["name"] if chosen else "-",
                          pilihan["ip_komputer"] or "-",ip,
                          pilihan["catatan"]))
            konektivitas=check_connectivity(
                ip,source_address=pilihan["ip_komputer"])
            self._set_dash("konektivitas",
                           "terhubung" if konektivitas["terhubung"]
                           else "tidak menjawab")
            self._log("[KONEKTIVITAS] IP ONT=%s TCP23=%s TCP80=%s ping=%s. %s"
                      % (ip,konektivitas["tcp_23"],konektivitas["tcp_80"],
                         konektivitas["ping"],konektivitas["catatan"]))
            self._set_status("interface: "+(chosen["name"] if chosen else "-"))
        self._run(work)
    def on_unlock(self):
        ip=self.ip.get().strip(); mac=self.mac.get().strip() or None
        user=self.user.get(); pw=self.pw.get(); method=self.method.get()
        if not user or not pw:
            messagebox.showwarning("UNLOCK IDN_XL",
                "Isi username dan password Telnet sah milik kamu dulu.")
            return
        if not messagebox.askyesno("UNLOCK IDN_XL",
                "Jalankan aksi UNLOCK IDN_XL ke "+ip+" lewat "+
                METHOD_LABEL[method]+"?\n"
                "Selama profil NEEDS_VALIDATION, tidak ada command "
                "perubahan yang dikirim."):
            return
        self.logger._redact.add_secret(pw)
        self._set_dash("method",METHOD_LABEL[method])
        self._set_dash("ip_ont",ip)
        def work():
            self._set_dash("progress","UNLOCK IDN_XL berjalan (BAT executor, "+
                           METHOD_LABEL[method]+")...")
            self._set_status("UNLOCK IDN_XL via "+METHOD_LABEL[method]+" ...")
            try:
                r=run_unlock_executor(
                    ip=ip,mac=mac,username=user,password=pw,confirm=True,
                    method=method,
                    on_line=lambda line: self._log(line))
            except Exception as e:
                self._log("[UNLOCK IDN_XL] Gagal menjalankan executor: "+str(e))
                self._set_dash("progress","GAGAL")
                self._set_status("UNLOCK IDN_XL gagal")
                return
            finally:
                self.root.after(0,lambda: self.pw.delete(0,"end"))
            self._set_dash("compat",r["status"])
            self._set_dash("progress",r["status"]+" (exit_code="+str(r["exit_code"])+")")
            self._set_status("UNLOCK IDN_XL: "+r["status"])
        self._run(work)

    def on_backup(self):
        src=filedialog.askopenfilename(title="Pilih file config hasil ekspor resmi ONT")
        if not src: return
        dest=filedialog.askdirectory(title="Folder backup")
        if not dest: return
        try:
            out=backup_mod.backup_config(src,dest,model="FiberHome")
            self._log(f"Backup tersimpan: {out}"); self._set_dash("backup",out)
        except Exception as e:
            messagebox.showerror("Backup gagal",str(e))
    def on_restore(self):
        src=filedialog.askopenfilename(title="Pilih file backup")
        if not src: return
        dest=filedialog.asksaveasfilename(title="Simpan sebagai (upload manual via menu resmi ONT)")
        if not dest: return
        try:
            out=backup_mod.prepare_restore(src,dest)
            self._log(f"File restore disiapkan: {out}. Upload manual lewat menu resmi ONT.")
        except Exception as e:
            messagebox.showerror("Restore gagal",str(e))

def main():
    if HAS_CTK:
        ctk.set_appearance_mode("dark")
        root=ctk.CTk()
    else:
        root=tk.Tk()
    App(root)
    root.mainloop()
