import ssl
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse

app = FastAPI(title="SecureCommHub")

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return """
    <html dir="rtl">
        <head><meta charset="utf-8"><title>SecureCommHub</title></head>
        <body style="font-family: sans-serif; text-align: center; padding-top: 50px; background: #121212; color: #fff;">
            <h2>✅ نظام الاتصالات الآمن يعمل بنجاح</h2>
            <p>الاتصال مشفر ومؤمن بالشهادات الرقمية.</p>
        </body>
    </html>
    """

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    client_ip = websocket.client.host
    print(f"\n[+] اتصال جديد وارد من: {client_ip}")
    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type", "DATA")
            payload = data.get("payload", "")
            print(f"[{client_ip}] استلام [{msg_type}]: {payload}")
            await websocket.send_json({"status": "received", "type": msg_type})
    except WebSocketDisconnect:
        print(f"[-] انقطع الاتصال مع: {client_ip}")

def run_server(port: int, cert_file: str, key_file: str, ca_file: str, require_client_cert: bool = False):
    print(f"\n[*] تشغيل الخادم الآمن على البورت {port} ...")
    ssl_reqs = ssl.CERT_REQUIRED if require_client_cert else ssl.CERT_OPTIONAL
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        ssl_keyfile=key_file,
        ssl_certfile=cert_file,
        ssl_ca_certs=ca_file,
        ssl_cert_reqs=ssl_reqs
    )
