# 🛡️ PortShield-Core

**PortShield-Core** is an automated security management framework, certificate authority, and Android client builder. It provides a centralized bilingual web dashboard (Arabic/English) to manage port forwarding (UPnP), issue TLS/mTLS & Let's Encrypt SSL certificates, and generate custom Android client applications (`APK`).

**PortShield-Core** هو إطار عمل متكامل لإدارة الاتصال الآمن، وتوليد الشهادات الرقمية، وبناء تطبيقات الأندرويد. توفر الأداة لوحة تحكم مركزية ثنائية اللغة (عربي/إنجليزي) لإدارة فتح البورتات تلقائياً عبر UPnP، وإصدار شهادات التشفير، وتوليد ملفات (`APK`) مخصصة بصلاحيات محددة.

---

## 📸 Dashboard Preview | واجهة الأداة

![PortShield-Core Dashboard](assets/dashboard.png)

---

## ✨ Key Features | المميزات الرئيسية

* **Automated APK Client Builder | بناء تلقائي لتطبيقات الأندرويد:**
  Generates custom Android client applications (`APK`) with specific peer names and permission levels (e.g., `DATA_ONLY`) directly from pre-compiled templates.
  *(توليد تطبيقات أندرويد مخصصة بأسماء أطراف وصلاحيات محددة مباشرة من القوالب الجاهزة).*

* **TLS / mTLS & Let's Encrypt SSL | إدارة الشهادات والتشفير:**
  Built-in peer certificate generator (`TLS / mTLS`) alongside automated `Let's Encrypt` SSL certificate issuance for custom domains (such as DuckDNS).
  *(توليد شهادات تشفير للأطراف مع دعم إصدار شهادات SSL مجانية للنطاقات المخصصة).*

* **Automated Port Management (UPnP) | إدارة وفتح البورتات تلقائياً:**
  Configure and open `TCP/UDP` ports directly on your router using UPnP from the web dashboard.
  *(ضبط وفتح البورتات تلقائياً على الراوتر عبر تقنية UPnP بضغطة زر).*

* **Bilingual Web Dashboard & Live Logs | لوحة تحكم ثنائية اللغة وسجل فوري:**
  Clean dark-mode interface supporting both Arabic and English, complete with a real-time system status console and IP/Port monitoring.
  *(واجهة داكنة تدعم العربية والإنجليزية مع شاشة سجلات فورية لمراقبة حالة النظام والاتصال).*

---

## 🛠️ Prerequisites | المتطلبات الأساسية

Make sure you have the following installed on your Linux system (تأكد من توفر الأدوات التالية على نظامك):
* `Python 3.8+`
* `git`
* `openjdk-17-jdk` & `apktool` / `apksigner` *(for local APK modification & signing / لتعديل وتوقيع التطبيقات محلياً)*

---

## 🚀 Installation & Setup | التثبيت والإعداد

```bash
# 1. Clone the repository | استنساخ المستودع
git clone https://github.com/godemhmd/PortShield-Core.git

# 2. Navigate to the project directory | الدخول لمجلد المشروع
cd PortShield-Core

# 3. Create and activate a Python virtual environment | إنشاء وتفعيل البيئة الافتراضية
python3 -m venv venv
source venv/bin/activate

# 4. Install required dependencies | تثبيت المكتبات المطلوبة
pip install -r requirements.txt
```

> **Note | ملاحظة:** Ensure the compiled `base.apk` template is located inside the `android_template/` directory before generating clients. *(تأكد من وجود ملف القالب `base.apk` داخل مجلد `android_template/` قبل البدء بتوليد التطبيقات).*

---

## 💻 Usage | طريقة التشغيل

To start the **PortShield-Core** control server in one command (لتشغيل لوحة التحكم بأمر واحد):

```bash
cd ~/secure-comm-hub && source venv/bin/activate && python3 main.py
```

Once started, open your browser and navigate to `https://localhost:8443` (or the local URL displayed in your terminal).
*(بعد التشغيل، افتح المتصفح وادخل إلى الرابط `https://localhost:8443` أو الرابط الظاهر في التيرمينال).*

---

## 📁 Project Structure | هيكلة المشروع

```text
PortShield-Core/
├── .github/workflows/   # GitHub Actions CI/CD for building base.apk
├── android_src/         # Android client source code
├── android_template/    # Holds the compiled base.apk template
├── assets/              # Screenshots and media for documentation
├── main.py              # Main entry point for the control hub
└── requirements.txt     # Python dependencies
```

---

## ⚠️ Disclaimer | إخلاء مسؤولية

This tool is developed strictly for **educational purposes, authorized security testing, and controlled lab environments**. The developer is not responsible for any misuse or unauthorized activities conducted with this software.

تم تطوير هذه الأداة حصرياً **للأغراض التعليمية، واختبارات الأمان المصرح بها، والبيئات المعملية المعزولة**. المطور غير مسؤول عن أي استخدام غير قانوني أو غير مصرح به لهذه الأداة.
