import secrets
from cryptography.hazmat.primitives.serialization import pkcs12
import os
import datetime
import subprocess
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

CERTS_DIR = "certs"

class CertManager:
    def __init__(self):
        os.makedirs(CERTS_DIR, exist_ok=True)
        self.ca_key_path = os.path.join(CERTS_DIR, "ca.key")
        self.ca_cert_path = os.path.join(CERTS_DIR, "ca.crt")
        self.server_key_path = os.path.join(CERTS_DIR, "server.key")
        self.server_cert_path = os.path.join(CERTS_DIR, "server.crt")

    def init_root_ca(self, common_name="SecureCommRootCA"):
        if os.path.exists(self.ca_cert_path):
            return

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COMMON_NAME, common_name),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "SecureCommHub"),
        ])

        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(datetime.datetime.now(datetime.timezone.utc))
            .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=36500))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(key, hashes.SHA256())
        )

        with open(self.ca_key_path, "wb") as f:
            f.write(key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.TraditionalOpenSSL,
                serialization.NoEncryption()
            ))
        with open(self.ca_cert_path, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))

        self.generate_signed_cert("localhost", role="SERVER", is_server=True)
        print("[+] تم إنشاء الختم الرئيسي (Root CA) وشهادة التجربة بنجاح.")

    def generate_signed_cert(self, name: str, role: str = "DATA_ONLY", is_server: bool = False):
        with open(self.ca_key_path, "rb") as f:
            ca_key = serialization.load_pem_private_key(f.read(), password=None)
        with open(self.ca_cert_path, "rb") as f:
            ca_cert = x509.load_pem_x509_certificate(f.read())

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = x509.Name([
            x509.NameAttribute(NameOID.COMMON_NAME, name),
            x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, f"ROLE:{role}"),
        ])

        builder = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(ca_cert.subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(datetime.datetime.now(datetime.timezone.utc))
            .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=36500))
        )

        if is_server:
            builder = builder.add_extension(
                x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False
            )

        cert = builder.sign(ca_key, hashes.SHA256())

        if is_server:
            key_file, cert_file = self.server_key_path, self.server_cert_path
        else:
            client_dir = os.path.join(CERTS_DIR, f"client_{name}")
            os.makedirs(client_dir, exist_ok=True)
            key_file = os.path.join(client_dir, f"{name}.key")
            cert_file = os.path.join(client_dir, f"{name}.crt")
            with open(os.path.join(client_dir, "ca.crt"), "wb") as f:
                f.write(ca_cert.public_bytes(serialization.Encoding.PEM))

        with open(key_file, "wb") as f:
            f.write(key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.TraditionalOpenSSL,
                serialization.NoEncryption()
            ))
        with open(cert_file, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))


        if not is_server:
            p12_pass = secrets.token_urlsafe(12)
            p12_data = pkcs12.serialize_key_and_certificates(
                name=name.encode(),
                key=key,
                cert=cert,
                cas=[ca_cert],
                encryption_algorithm=(
                    serialization.PrivateFormat.PKCS12.encryption_builder()
                    .kdf_rounds(2048)
                    .key_cert_algorithm(pkcs12.PBES.PBESv1SHA1And3KeyTripleDESCBC)
                    .hmac_hash(hashes.SHA1())
                    .build(p12_pass.encode())
                )
            )
            with open(os.path.join(client_dir, f"{name}.p12"), "wb") as f:
                f.write(p12_data)
            with open(os.path.join(client_dir, "password.txt"), "w") as f:
                f.write(p12_pass)
            print(f"[+] تم إصدار شهادة '{name}' بصلاحية [{role}] | كلمة مرور الشهادة: {p12_pass}")
            return p12_pass

    def request_letsencrypt_cert(self, domain: str, email: str):
        print(f"[*] جاري طلب شهادة رسمية معترف بها في كروم للنطاق: {domain} ...")
        cmd = [
            "sudo", "certbot", "certonly", "--standalone",
            "-d", domain, "--email", email, "--agree-tos", "--non-interactive"
        ]
        try:
            subprocess.run(cmd, check=True)
            self.server_cert_path = f"/etc/letsencrypt/live/{domain}/fullchain.pem"
            self.server_key_path = f"/etc/letsencrypt/live/{domain}/privkey.pem"
            print("[+] تم استخراج شهادة Let's Encrypt بنجاح!")
        except Exception as e:
            print(f"[!] فشل استخراج الشهادة (تأكد أن البورت 80 مفتوح وموجه لهذا الجهاز): {e}")
