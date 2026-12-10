import subprocess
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

active_clients = {}
recent_messages = []

class CommandReq(BaseModel):
    target: str = "all"
    command: str

@app.post("/api/send")
async def send_command_to_client(req: CommandReq):
    if not active_clients:
        return {"ok": False, "message": "لا يوجد أي هاتف متصل حالياً."}
    sent = 0
    for cid, ws in list(active_clients.items()):
        if req.target == "all" or req.target == cid:
            try:
                await ws.send_json({"type": "CMD", "payload": req.command})
                sent += 1
            except Exception:
                active_clients.pop(cid, None)
    print(f"[>] تم إرسال الأمر إلى ({sent}) جهاز: {req.command}")
    return {"ok": True, "message": f"تم إرسال الأمر بنجاح إلى ({sent}) جهاز."}

@app.get("/api/messages")
async def get_messages():
    msgs = list(recent_messages)
    recent_messages.clear()
    return {"clients": list(active_clients.keys()), "messages": msgs}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    client_ip = websocket.client.host
    client_id = f"{client_ip}:{websocket.client.port}"
    active_clients[client_id] = websocket
    msg_in = f"[+] اتصال مستمر جديد من: {client_id}"
    print(msg_in)
    recent_messages.append(msg_in)
    try:
        client_role = "FULL_ACCESS"
        while True:
            data = await websocket.receive_json()
            if "role" in data:
                client_role = data["role"]
            msg_type = data.get("type", "DATA")
            content = data.get("message") or data.get("payload") or str(data)
            if client_role == "CMD_ONLY" and msg_type == "DATA":
                warn = f"[⛔ مرفوض من {client_id}]: التطبيق مقيد بصلاحية CMD_ONLY"
                print(warn)
                recent_messages.append(warn)
                await websocket.send_json({"status": "denied", "reply": "مرفوض: صلاحيتك CMD_ONLY فقط"})
                continue
            if client_role == "DATA_ONLY" and msg_type == "CMD":
                warn = f"[⛔ مرفوض من {client_id}]: التطبيق مقيد بصلاحية DATA_ONLY"
                print(warn)
                recent_messages.append(warn)
                await websocket.send_json({"status": "denied", "reply": "مرفوض: صلاحيتك DATA_ONLY فقط"})
                continue
            log_line = f"[📩 رسالة من {client_id} ({client_role})]: {content}"
            print(log_line)
            recent_messages.append(log_line)
            await websocket.send_json({"status": "received", "reply": f"تم الاستلام: {content}"})
    except WebSocketDisconnect:
        active_clients.pop(client_id, None)
        msg_out = f"[-] انقطع الاتصال مع: {client_id}"
        print(msg_out)
        recent_messages.append(msg_out)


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
        apk_path = apk_builder.build_client_apk(name, host, port, p12_path, p12_password=p12_pass, role=req.role)
        return {"ok": True, "message": f"تم بناء التطبيق بنجاح: {apk_path} | كلمة مرور الشهادة (P12): {p12_pass}", "download_url": f"/api/apk/download/{name}"}
    except Exception as e:
        return {"ok": False, "message": f"خطأ أثناء البناء: {str(e)}"}

@app.get("/api/apk/download/{name}")
async def download_android_apk(name: str):
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in name).strip("_") or "client"
    path = f"generated_apks/PortShield_{safe_name}.apk"
    return FileResponse(path, filename=f"PortShield_{safe_name}.apk", media_type="application/vnd.android.package-archive")


class AdbReq(BaseModel):
    ip: str
    port: int = 5555

@app.post("/api/adb/connect")
async def adb_connect(req: AdbReq):
    target = f"{req.ip.strip()}:{req.port}"
    res = subprocess.run(["adb", "connect", target], capture_output=True, text=True)
    out = (res.stdout + res.stderr).strip()
    return {"ok": "connected" in out.lower(), "message": f"[ADB]: {out}"}

@app.post("/api/adb/scrcpy")
async def adb_scrcpy(req: AdbReq):
    target = f"{req.ip.strip()}:{req.port}"
    subprocess.Popen(["scrcpy", "-s", target, "--window-title", f"PortShield Mirror ({target})"])
    return {"ok": True, "message": f"🖥️ تم تشغيل نافذة البث المباشر (scrcpy) للجهاز {target}"}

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
