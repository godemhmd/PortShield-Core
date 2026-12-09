import os
import json
import shutil
import zipfile
import subprocess

class APKBuilder:
    def __init__(self, template_path="android_template/base.apk", output_dir="generated_apks"):
        self.template_path = template_path
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.keystore_path = os.path.join(self.output_dir, "debug.keystore")
        self._ensure_keystore()

    def _ensure_keystore(self):
        if not os.path.exists(self.keystore_path):
            subprocess.run([
                "keytool", "-genkey", "-v",
                "-keystore", self.keystore_path,
                "-storepass", "android",
                "-alias", "androiddebugkey",
                "-keypass", "android",
                "-keyalg", "RSA",
                "-keysize", "2048",
                "-validity", "10000",
                "-dname", "CN=PortShield,O=Android,C=US"
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def build_client_apk(self, client_name: str, server_host: str, server_port: int, p12_path: str, p12_password: str = "NewPass123"):
        if not os.path.exists(self.template_path):
            raise FileNotFoundError(f"ملف القالب {self.template_path} غير موجود بعد.")

        safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in client_name).strip("_") or "client"
        unsigned_apk = os.path.join(self.output_dir, f"{safe_name}_unsigned.apk")
        final_apk = os.path.join(self.output_dir, f"PortShield_{safe_name}.apk")

        config_data = json.dumps({
            "client_name": client_name,
            "server_host": server_host,
            "server_port": int(server_port),
            "p12_password": p12_password
        }, indent=2).encode("utf-8")

        # نسخ الملفات من القالب مع استبعاد التوقيع القديم وحقن الإعدادات والشهادة
        with zipfile.ZipFile(self.template_path, 'r') as zin:
            with zipfile.ZipFile(unsigned_apk, 'w', zipfile.ZIP_DEFLATED) as zout:
                for item in zin.infolist():
                    if item.filename.startswith("META-INF/"):
                        continue
                    if item.filename in ("assets/config.json", "assets/client.p12"):
                        continue
                    zout.writestr(item, zin.read(item.filename))
                zout.writestr("assets/config.json", config_data)
                zout.write(p12_path, "assets/client.p12")

        # توقيع التطبيق النهائي ليعمل على أي هاتف أندرويد
        subprocess.run([
            "apksigner", "sign",
            "--ks", self.keystore_path,
            "--ks-pass", "pass:android",
            "--key-pass", "pass:android",
            "--out", final_apk,
            unsigned_apk
        ], check=True)

        if os.path.exists(unsigned_apk):
            os.remove(unsigned_apk)

        return final_apk
