import os, requests, gradio as gr
from openai import OpenAI
from gtts import gTTS
import tempfile, urllib.parse
import json, hashlib, time, uuid

groq_key = os.getenv("GROQ_API_KEY") or "dummy_key"
pay_key = os.getenv("PAYSTACK_SECRET_KEY") or "dummy"
admin_pw = os.getenv("ADMIN_PASSWORD") or "admin123"
client = OpenAI(api_key=groq_key,
 base_url="https://api.groq.com/openai/v1")
SYS = "You are Exquisite AI. Tables allowed, keep cell text short."
PAID = {}
CHAT_FILE = "exquisite_chats.json"
AT = chr(64)

def load_all():
    if not os.path.exists(CHAT_FILE):
        return {}
    try:
        with open(CHAT_FILE) as f:
            return json.load(f)
    except:
        return {}

def save_all(d):
    try:
        with open(CHAT_FILE, "w") as f:
            json.dump(d, f)
    except:
        pass

def user_key(u, p):
    s = u.strip().lower() + "|" + p.strip()
    return hashlib.sha256(s.encode()).hexdigest()[:16]

def get_list(u, p):
    if not u or not p:
        return gr.update(choices=[]), "Login"
    chats = load_all().get(user_key(u, p), {})
    items = sorted(chats.items(),
        key=lambda x: x[1].get("updated", 0),
        reverse=True)
    ch = []
    for cid, c in items:
        ch.append(c.get("title", "Chat")[:30]
            + " | " + cid)
    return gr.update(choices=ch), \
        "Welcome " + u + " Chats: " + str(len(ch))

def load_chat(sel, u, p, cur):
    if not sel or not u or not p:
        return [], cur, "Select chat"
    cid = sel.split(" | ")[-1]
    chat = load_all().get(user_key(u, p), {})
    chat = chat.get(cid, {})
    return chat.get("history", []), cid, \
        "Opened: " + chat.get("title", "Chat")

def new_chat(u, p):
    cid = str(uuid.uuid4())[:8]
    if u and p:
        k = user_key(u, p)
        d = load_all()
        d.setdefault(k, {})[cid] = {
            "title": "New", "history": [],
            "updated": time.time()}
        save_all(d)
    return [], cid, "New chat"

def save_chat(u, p, cid, hist):
    if not u or not p or not hist:
        return cid
    k = user_key(u, p)
    d = load_all()
    d.setdefault(k, {})
    if not cid:
        cid = str(uuid.uuid4())[:8]
    title = "New Chat"
    for h in hist:
        if isinstance(h, dict):
            if h.get("role") == "user":
                title = str(h.get(
                    "content", ""))[:40]
                break
    d[k][cid] = {"title": title,
        "history": hist,
        "updated": time.time()}
    save_all(d)
    return cid

def ask_ai(prompt, hist):
    msgs = [{"role": "system",
        "content": SYS}]
    for h in hist[-6:]:
        if isinstance(h, dict):
            if h.get("role") in [
                "user", "assistant"]:
                msgs.append({
                    "role": h["role"],
                    "content": str(
                        h.get("content", ""))})
    msgs.append({"role": "user",
        "content": prompt})
    models = ["llama-3.1-8b-instant",
        "openai/gpt-oss-120b"]
    for m in models:
        try:
            r = client.chat.completions.create(
                model=m, messages=msgs)
            return r.choices[0].message.content
        except:
            continue
    return "Error, try again"

def chat_fn(msg, hist, u, p, cid):
    if not msg:
        return hist, "", cid, "Type"
    hist = hist or []
    reply = ask_ai(msg, hist)
    hist.append({"role": "user",
        "content": msg})
    hist.append({"role": "assistant",
        "content": reply})
    nid = save_chat(u, p, cid, hist)
    st = "Saved" if u and p else "Login to save"
    return hist, "", nid, st

def real_image(prompt):
    if not prompt:
        return "Type", None
    url = "https://image.pollinations.ai/prompt/"
    url += urllib.parse.quote(prompt)
    url += "?width=1024&height=1024"
    try:
        r = requests.get(url, timeout=30)
        tmp = tempfile.NamedTemporaryFile(
            delete=False, suffix=".jpg")
        tmp.write(r.content)
        tmp.close()
        return "Image: " + prompt, tmp.name
    except:
        return "Image error", None

def ocr_image(path):
    try:
        from PIL import Image
        import pytesseract
        img = Image.open(path)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        w, h = img.size
        if w < 2000:
            img = img.resize((w*2, h*2))
        txt = pytesseract.image_to_string(
            img.convert("L")).strip()
        if txt and len(txt) > 20:
            return txt
        return pytesseract.image_to_string(
            img).strip()
    except:
        return ""

def doc_fn(file, q):
    if file is None:
        return "Upload first"
    try:
        path = file.name
        if not hasattr(file, "name"):
            path = file
        low = path.lower()
        text = ""
        if low.endswith(".pdf"):
            from PyPDF2 import PdfReader
            reader = PdfReader(path)
            for pg in reader.pages[:5]:
                text += pg.extract_text() or ""
        elif low.endswith(".txt"):
            with open(path, errors="ignore") as f:
                text = f.read()[:8000]
        elif low.endswith(
            (".jpg", ".jpeg", ".png", ".webp")):
            text = ocr_image(path)
            if not text:
                return "Could not read text. Bright light, hold still."
            if not q:
                q = "Answer all questions step by step."
            if q.strip().lower() == "answer":
                q = "Answer all questions step by step."
            prompt = "Document: " + text[:6000]
            prompt += " Q: " + q
            return ask_ai(prompt, [])
        else:
            return "PDF, TXT, JPG or PNG only"
    except Exception as e:
        return "Could not read: " + str(e)[:300]
    if not text.strip():
        return "Could not read any text"
    if not q:
        q = "Summarize"
    return ask_ai(
        "Doc: " + text[:6000] + " Q: " + q, [])

def audio_fn(aud, q):
    if aud is None:
        return "Upload first", None
    try:
        path = aud.name
        if not hasattr(aud, "name"):
            path = aud
        with open(path, "rb") as f:
            tr = client.audio.transcriptions.create(
                model="whisper-large-v3-turbo",
                file=f)
        if not q:
            q = "Summarize"
        ans = ask_ai(
            "Said: " + tr.text + " Q: " + q, [])
        tmp = tempfile.NamedTemporaryFile(
            delete=False, suffix=".mp3")
        gTTS(text=ans[:500], lang="en").save(
            tmp.name)
        return "Said: " + tr.text + \
            " Ans: " + ans, tmp.name
    except:
        return "Audio error", None

def start_pay(email, plan):
    if not email or AT not in email:
        return "Enter email", ""
    amt = 500
    if plan != "Logo GH5":
        amt = 1000
    head = {}
    head["Authorization"] = "Bearer " + pay_key
    head["Content-Type"] = "application/json"
    data = {"email": email, "amount": amt}
    data["callback_url"] = \
        "https://exquisite-ai.onrender.com"
    try:
        u = "https://api.paystack.co/"
        u = u + "transaction/initialize"
        r = requests.post(u, json=data,
            headers=head, timeout=30)
        j = r.json()
        link = j["data"]["authorization_url"]
        ref = j["data"]["reference"]
        return "Pay: " + link + \
            " Ref: " + ref, ref
    except:
        return "Pay error", ""

