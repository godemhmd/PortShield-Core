from core.network import NetworkManager
from core.certs import CertManager
from server import run_server

def menu():
    net = NetworkManager()
    certs = CertManager()
    certs.init_root_ca()

    current_port = 8443
    current_proto = "TCP"

    while True:
        print("\n" + "="*45)
        print("   أداة الاتصالات الشبكية الآمنة (v0.1 Beta)")
        print("="*45)
        print(f"• IP الداخلي : {net.get_local_ip()}")
        print(f"• IP الخارجي : {net.get_public_ip()}")
        print(f"• البورت الحالي: {current_port} ({current_proto})")
        print("-" * 45)
        print("1. ضبط رقم ونوع البورت وفتحه (UFW + UPnP)")
        print("2. إصدار شهادة رسمية لكروم/أندرويد (Let's Encrypt)")
        print("3. إصدار شهادة خاصة لطرف جديد (تحديد الصلاحيات)")
        print("4. تشغيل الخادم واستقبال الاتصالات (وضع التصفح + التطبيقات)")
        print("5. تشغيل الخادم بوضع الحماية القصوى (يرفض أي اتصال بدون شهادة عميل)")
        print("0. خروج")
        
        choice = input("\nاختر رقماً: ").strip()

        if choice == "1":
            current_port = int(input("أدخل رقم البورت المطلوب (مثلاً 8443): "))
            current_proto = input("أدخل البروتوكول (TCP / UDP): ").strip().upper() or "TCP"
            net.allow_ufw_port(current_port, current_proto)
            if net.open_port_upnp(current_port, current_proto):
                print("[+] تم فتح البورت في الراوتر تلقائياً عبر UPnP!")
        elif choice == "2":
            domain = input("أدخل اسم النطاق (مثلاً myname.duckdns.org): ").strip()
            email = input("أدخل بريدك الإلكتروني للتنبيهات: ").strip()
            certs.request_letsencrypt_cert(domain, email)
        elif choice == "3":
            name = input("أدخل اسم الطرف (مثلاً Ahmad_Android): ").strip()
            print("اختر الصلاحية:\n  1. بيانات فقط (DATA_ONLY)\n  2. أوامر فقط (CMD_ONLY)\n  3. صلاحية كاملة (FULL_ACCESS)")
            r_choice = input("رقم الصلاحية: ").strip()
            role = {"1": "DATA_ONLY", "2": "CMD_ONLY", "3": "FULL_ACCESS"}.get(r_choice, "DATA_ONLY")
            certs.generate_signed_cert(name, role=role)
        elif choice == "4":
            run_server(current_port, certs.server_cert_path, certs.server_key_path, certs.ca_cert_path, require_client_cert=False)
        elif choice == "5":
            run_server(current_port, certs.server_cert_path, certs.server_key_path, certs.ca_cert_path, require_client_cert=True)
        elif choice == "0":
            break

if __name__ == "__main__":
    menu()
