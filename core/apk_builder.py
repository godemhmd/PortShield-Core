import os
import json
import shutil
import subprocess

TEMPLATE_APK = "android_template/base.apk"
OUTPUT_DIR = "output_apks"
KEYSTORE_PATH = "certs/android_signing.jks"

class APKBuilder:
    def __init__(self):
        os.makedirs("android_template", exist_ok=True)
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        os.makedirs("certs", exist_ok=True)
        self._ensure_keystore()

    def _ensure_keystore(self):
        if not os.path.exists(KEYSTORE_PATH):
            cmd = [
                "keytool", "-genkeypair", "-v",
                "-keystore", KEYSTORE_PATH,
                "-alias", "portshield",
                "-keyalg", "RSA", "-keysize", "2048",
                "-validity", "36500",
                "-storepass", "PortShield123",
                "-keypass", "PortShield123",
                "-dname", "CN=PortShield, OU=Core, O=Security, L=Net, S=Net, C=SY"
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def build_client_apk(self, client_name: str, role: str, host: str, port: int, p12_path: str) -> str:
        if not os.path.exists(TEMPLATE_APK):
            raise FileNotFoundError("ملف القالب android_template/base.apk غير موجود بعد.")

        work_dir = f"/tmp/apk_build_{client_name}"
        if os.path.exists(work_dir):
            shutil.rmtree(work_dir)

        # 1. فك القالب الأساسي
        subprocess.run(["apktool", "d", TEMPLATE_APK, "-o", work_dir, "-f"], check=True, stdout=subprocess.DEVNULL)

        # 2. حقن ملف الشهادة وإعدادات الخادم داخل assets
        assets_dir = os.path.join(work_dir, "assets")
        os.makedirs(assets_dir, exist_ok=True)
        shutil.copy(p12_path, os.path.join(assets_dir, "client.p12"))

        config = {
            "client_name": client_name,
            "role": role,
            "server_host": host,
            "server_port": port,
            "p12_password": "PortShieldAndroid"
        }
        with open(os.path.join(assets_dir, "config.json"), "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

        # 3. إعادة تجميع التطبيق
        unsigned_apk = f"/tmp/{client_name}_unsigned.apk"
        aligned_apk = f"/tmp/{client_name}_aligned.apk"
        final_apk = os.path.join(OUTPUT_DIR, f"{client_name}.apk")

        subprocess.run(["apktool", "b", work_dir, "-o", unsigned_apk], check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["zipalign", "-f", "-p", "4", unsigned_apk, aligned_apk], check=True, stdout=subprocess.DEVNULL)

        # 4. توقيع التطبيق ليقبل التثبيت على أندرويد
        subprocess.run([
            "apksigner", "sign",
            "--ks", KEYSTORE_PATH,
            "--ks-key-alias", "portshield",
            "--ks-pass", "pass:PortShield123",
            "--key-pass", "pass:PortShield123",
            "--out", final_apk,
            aligned_apk
        ], check=True)

        # تنظيف الملفات المؤقتة
        shutil.rmtree(work_dir, ignore_errors=True)
        for tmp_f in (unsigned_apk, aligned_apk):
            if os.path.exists(tmp_f):
                os.remove(tmp_f)

        return final_apk
