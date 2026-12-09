import socket, requests, miniupnpc, subprocess, re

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
        urls = ["https://ifconfig.me", "https://icanhazip.com", "https://amazonaws.com"]
        for url in urls:
            try:
                res = requests.get(url, timeout=4).text.strip()
                if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", res):
                    return res
            except Exception:
                continue
        return "Unavailable"

    @staticmethod
    def open_port_upnp(port: int, protocol: str = "TCP") -> bool:
        try:
            upnp = miniupnpc.UPnP()
            upnp.discoverdelay = 200
            upnp.discover()
            upnp.selectigd()
            upnp.addportmapping(port, protocol.upper(), NetworkManager.get_local_ip(), port, "PortShield", "")
            return True
        except Exception:
            return False

    @staticmethod
    def allow_ufw_port(port: int, protocol: str = "tcp"):
        try:
            subprocess.run(["sudo", "ufw", "allow", f"{port}/{protocol.lower()}"], check=True)
        except Exception:
            pass
