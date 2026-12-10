from fastapi.responses import FileResponse
from core.apk_builder import APKBuilder
import ssl, webbrowser, threading
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from core.network import NetworkManager
from core.certs import CertManager

app = FastAPI(title="PortShield-Core")
net = NetworkManager()
certs = CertManager()

state = {"port": 8443, "proto": "TCP"}

class PortReq(BaseModel):
    port: int
    proto: str

class ClientCertReq(BaseModel):
    name: str
    role: str
    mode: str = "local"
    custom_host: str = ""
    custom_port: int = 8443

class SSLReq(BaseModel):
    domain: str
    email: str

@app.get("/", response_class=HTMLResponse)
async def dashboard():
    with open("templates/index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/api/status")
async def get_status():
    return {
        "local_ip": net.get_local_ip(),
        "public_ip": net.get_public_ip(),
        "port": state["port"],
        "proto": state["proto"]
    }

@app.post("/api/port")
async def configure_port(req: PortReq):
    state["port"] = req.port
    state["proto"] = req.proto
    net.allow_ufw_port(req.port, req.proto)
    upnp_ok = net.open_port_upnp(req.port, req.proto)
    msg = f"تم ضبط البورت {req.port}/{req.proto}. " + ("تم الفتح عبر UPnP." if upnp_ok else "تأكد من توجيهه في الراوتر يدوياً.")
    return {"ok": True, "message": msg}

@app.post("/api/certs/client")
async def create_client_cert(req: ClientCertReq):
    certs.generate_signed_cert(req.name.strip(), role=req.role)
    return {"ok": True, "message": f"تم إصدار شهادة '{req.name}' بصلاحية [{req.role}] بنجاح."}

@app.post("/api/certs/ssl")
async def create_ssl_cert(req: SSLReq):
    certs.request_letsencrypt_cert(req.domain.strip(), req.email.strip())
    return {"ok": True, "message": f"تمت محاولة إصدار شهادة SSL للنطاق {req.domain}. راجع الطرفية للتفاصيل."}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    client_ip = websocket.client.host
    print(f"[+] اتصال جديد وارد من: {client_ip}")
    try:
        while True:
            data = await websocket.receive_json()
            await websocket.send_json({"status": "received", "type": data.get("type", "DATA")})
    except WebSocketDisconnect:
        print(f"[-] انقطع الاتصال مع: {client_ip}")


apk_builder = APKBuilder()

@app.post("/api/apk/build")
async def build_android_apk(req: ClientCertReq):
    name = req.name.strip()
    p12_pass = certs.generate_signed_cert(name, role=req.role)
    p12_path = f"certs/client_{name}/{name}.p12"
    if req.mode == "local":
        host = net.get_local_ip()
        port = state["port"]
    elif req.mode == "custom" and req.custom_host.strip():
        host = req.custom_host.strip()
        port = int(req.custom_port) if req.custom_port else state["port"]
    else:
        host = net.get_public_ip()
        port = state["port"]
    try:
        apk_path = apk_builder.build_client_apk(name, host, port, p12_path, p12_password=p12_pass)
        return {"ok": True, "message": f"تم بناء التطبيق بنجاح: {apk_path} | كلمة مرور الشهادة (P12): {p12_pass}", "download_url": f"/api/apk/download/{name}"}
    except Exception as e:
        return {"ok": False, "message": f"خطأ أثناء البناء: {str(e)}"}

@app.get("/api/apk/download/{name}")
async def download_android_apk(name: str):
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in name).strip("_") or "client"
    path = f"generated_apks/PortShield_{safe_name}.apk"
    return FileResponse(path, filename=f"PortShield_{safe_name}.apk", media_type="application/vnd.android.package-archive")

def start_web_ui(port: int = 8443):
    certs.init_root_ca()
    state["port"] = port
    threading.Timer(1.5, lambda: webbrowser.open(f"https://localhost:{port}")).start()
    print(f"\n🚀 لوحة التحكم تعمل الآن على: https://localhost:{port}")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        ssl_keyfile=certs.server_key_path,
        ssl_certfile=certs.server_cert_path,
        ssl_ca_certs=certs.ca_cert_path,
        ssl_cert_reqs=ssl.CERT_OPTIONAL
    )
