import socket
import requests
import miniupnpc
import subprocess

class NetworkManager:
    @staticmethod
    def get_local_ip() -> str:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

    @staticmethod
    def get_public_ip() -> str:
        try:
            return requests.get("https://ipify.org", timeout=5).text.strip()
        except Exception:
            return "غير متوفر (تأكد من الاتصال بالإنترنت)"

    @staticmethod
    def open_port_upnp(port: int, protocol: str = "TCP") -> bool:
        try:
            upnp = miniupnpc.UPnP()
            upnp.discoverdelay = 200
            upnp.discover()
            upnp.selectigd()
            local_ip = NetworkManager.get_local_ip()
            upnp.addportmapping(port, protocol.upper(), local_ip, port, "SecureCommHub", "")
            return True
        except Exception as e:
            print(f"[!] فشل الفتح التلقائي UPnP (يمكنك فتحه يدوياً من الراوتر): {e}")
            return False

    @staticmethod
    def allow_ufw_port(port: int, protocol: str = "tcp"):
        try:
            subprocess.run(["sudo", "ufw", "allow", f"{port}/{protocol.lower()}"], check=True)
            print(f"[+] تم السماح للبورت {port}/{protocol} في جدار الحماية.")
        except Exception:
            print("[*] جدار الحماية UFW غير مفعل أو لا يحتاج تعديل.")
