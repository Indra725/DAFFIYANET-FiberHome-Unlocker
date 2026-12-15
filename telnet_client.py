"""Klien Telnet manual: hanya login dengan kredensial yang dimasukkan pengguna.
Tidak ada bypass, tidak ada kredensial bawaan, tidak ada perintah karangan.
"""
import socket, time

class TelnetError(Exception):
    pass

class TelnetClient:
    def __init__(self, host, port=23, timeout=8, sock_factory=None,
                 source_address=None):
        self.host=host; self.port=port; self.timeout=timeout
        # source_address: IP komputer pada interface terpilih (LAN/
        # WIRELESS). Binding hanya bila diberikan; ini tidak mengubah
        # konfigurasi jaringan komputer.
        self.source_address=source_address
        def default_factory():
            kw={}
            if source_address:
                kw["source_address"]=(source_address,0)
            return socket.create_connection((host,port),timeout=timeout,**kw)
        self._factory=sock_factory or default_factory
        self.sock=None; self.banner=""
    @property
    def is_connected(self):
        return self.sock is not None
    def connect(self):
        try:
            self.sock=self._factory()
        except (socket.timeout, TimeoutError):
            raise TelnetError(
                f"Koneksi ke {self.host}:{self.port} timeout. "
                "Cek IP ONT, kabel/WiFi, dan apakah Telnet diaktifkan "
                "di ACL Settings.")
        except ConnectionRefusedError:
            raise TelnetError(
                f"Port {self.port} di {self.host} menolak koneksi. "
                "Telnet kemungkinan tertutup oleh ACL/firmware.")
        except OSError as e:
            if self.source_address and getattr(e,"errno",None) in (
                    99,100,49,10049,10051):  # EADDRNOTAVAIL dkk.
                raise TelnetError(
                    f"Binding source address {self.source_address} "
                    f"(interface terpilih) gagal: {e}. IP itu mungkin "
                    "sudah tidak aktif di interface tersebut.")
            raise TelnetError(
                f"Tidak bisa terhubung ke {self.host}:{self.port}. "
                f"Cek jaringan lokal. Detail: {e}")
        self.banner=self._read_available()
        return self.banner
    def _read_available(self, wait=1.2):
        if not self.sock: return ""
        self.sock.settimeout(wait)
        chunks=[]
        try:
            while True:
                data=self.sock.recv(4096)
                if not data: break
                chunks.append(data)
                if len(data)<4096: break
        except (socket.timeout, TimeoutError, OSError):
            pass
        raw=b"".join(chunks)
        # Buang negosiasi Telnet IAC sederhana
        out=bytearray(); i=0
        while i<len(raw):
            if raw[i]==255 and i+2<len(raw):
                i+=3; continue
            out.append(raw[i]); i+=1
        return out.decode("utf-8","replace")
    def login(self, username, password):
        """Kirim username/password apa adanya. Kembalikan respons perangkat.
        Keberhasilan dinilai dari respons, bukan diklaim sepihak."""
        if not self.sock:
            raise TelnetError("Belum terhubung. Tekan CONNECT dulu.")
        try:
            return self._login_inner(username, password)
        except (BrokenPipeError, ConnectionResetError, OSError) as e:
            self.close()
            raise TelnetError(
                "Koneksi Telnet terputus di tengah login. "
                f"Sambungkan ulang. Detail: {e}")
    def _login_inner(self, username, password):
        self.sock.sendall((username+"\r\n").encode())
        time.sleep(0.3)
        r1=self._read_available()
        self.sock.sendall((password+"\r\n").encode())
        time.sleep(0.3)
        r2=self._read_available()
        return (r1+r2).strip()
    def send_line(self, line):
        if not self.sock:
            raise TelnetError("Belum terhubung. Tekan CONNECT dulu.")
        self.sock.sendall((line+"\r\n").encode())
    def read_available(self, wait=1.5):
        import time; time.sleep(0.3)
        return self._read_available(wait)
    def close(self):
        if self.sock:
            try: self.sock.close()
            except OSError: pass
            self.sock=None
