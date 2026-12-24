import os
import base64
import requests
import gradio as gr
from openai import OpenAI
from gtts import gTTS
import tempfile, urllib.parse
import json, hashlib, time, uuid

groq_key = os.getenv("GROQ_API_KEY") or "dummy_key"
openrouter_key = os.getenv("OPENROUTER_API_KEY")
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

def vision_answer(path, q):
    try:
        from PIL import Image
        import io
        img = Image.open(path)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        img.thumbnail((1200, 1200))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=70)
        b64 = base64.b64encode(
            buf.getvalue()).decode("utf-8")
        if not q:
            q = "Read this image and answer all questions in it step by step."
        head = {"Authorization":
         "Bearer " + str(openrouter_key),
         "Content-Type": "application/json"}
        models = [
         "nvidia/nemotron-3.5-super-vl:free",
         "google/gemma-4-31b-it:free",
         "google/gemma-4-26b-a4b-it:free"]
 "google/gemma-4-31b-it:free",
 "google/gemma-4-26b-a4b-it:free",
 "nvidia/nemotron-3.5-super-vl:free"]
        for m in models:
            try:
                data = {"model": m,
                 "messages": [{"role": "user",
                  "content": [
                   {"type": "text", "text": q},
                   {"type": "image_url",
                    "image_url": {"url":
                     "data:image/jpeg;base64," + b64}}]}]}
                r = requests.post(
                 "https://openrouter.ai/api/v1/chat/completions",
                 headers=head, json=data, timeout=90)
                j = r.json()
                if "choices" not in j:
                    return str(j)[:400]
                ans = j["choices"][0]["message"]["content"]
                if ans and len(ans) > 20:
                    return ans
            except:
                continue
        return ""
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
            if not openrouter_key:
                return "Add OPENROUTER_API_KEY in Render"
            ans = vision_answer(path, q)
            if not ans:
                return "Vision AI busy, tap Ask again"
            return ans
                        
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

def verify_pay(ref, plan):
    if not ref:
        return "Paste Ref", False, "Not paid"
    head = {"Authorization": "Bearer " + pay_key}
    try:
        u = "https://api.paystack.co/"
        u = u + "transaction/verify/" + ref
        r = requests.get(u, headers=head,
            timeout=30)
        j = r.json()
        if j["data"]["status"] == "success":
            PAID[ref] = plan
            return "Paid!", True, "PAID - " + plan
        return "Not yet", False, "Not paid"
    except:
        return "Verify error", False, "Not paid"

def logo_fn(prompt, paid, st):
    if not paid:
        return "Pay GH5 first", None
    return real_image("Logo: " + prompt)

def video_fn(prompt, paid):
    if not paid:
        return "Pay GH10 first", None
    return real_image("Thumb: " + prompt)

def admin_login(pwd):
    if pwd != admin_pw:
        return "Denied", False
    lc = 0
    vc = 0
    for v in PAID.values():
        if "Logo" in v:
            lc += 1
        if "Video" in v:
            vc += 1
    txt = "ADMIN OK Total: " + str(len(PAID))
    txt += " Logo: " + str(lc)
    txt += " Video: " + str(vc)
    txt += " GH: " + str(lc*5 + vc*10)
    return txt, True

def adm(r, p, a):
    if not a:
        return "Unlock Admin"
    if not r:
        return "Enter Ref"
    PAID[r] = p
    return "OK " + r
COLOR_CSS = """
@keyframes cc{
0%{background:#fff}20%{background:#800080}
40%{background:#1e3aff}60%{background:#ff1493}
80%{background:#00a651}100%{background:#ffd700}}
body,.gradio-container{
animation:cc 300s infinite;}
html,body{height:100%;margin:0;
overflow:hidden !important;}
.gradio-container{height:100dvh !important;
max-height:100dvh !important;
padding:6px 10px !important;
overflow:hidden !important;
box-sizing:border-box;}
footer{display:none !important;}
h1{font-size:24px !important;margin:0 !important;}
.gradio-container .prose p{margin:0 !important;
font-size:13px !important;white-space:nowrap;
overflow:hidden;text-overflow:ellipsis;}
.tabitem{height:calc(100dvh - 155px) !important;
overflow-y:auto !important;
overflow-x:hidden !important;
padding-top:14px !important;
padding-bottom:24px !important;
box-sizing:border-box !important;}
.tabitem label{margin-top:6px !important;}
#chatbot{height:calc(100dvh - 320px) !important;
min-height:200px !important;}
#chatbot .wrap{height:100% !important;}
#input-row{flex-wrap:nowrap !important;
gap:8px !important;}
#ask-btn{min-width:70px !important;
max-width:80px !important;}
#status-box input{font-size:12px !important;
padding:4px 8px !important;}
.chatbot .message,.chatbot .prose{
overflow-x:auto !important;}
.chatbot table{display:table !important;
width:max-content !important;
min-width:650px !important;
table-layout:auto !important;
border-collapse:collapse !important;}
.chatbot th,.chatbot td{
padding:10px !important;
text-align:left !important;
min-width:180px !important;
max-width:280px !important;
word-break:keep-all !important;
overflow-wrap:normal !important;
white-space:normal !important;
vertical-align:top !important;}
"""
with gr.Blocks(title="Exquisite AI") as demo:
    gr.Markdown("# Exquisite AI")
    gr.Markdown(
        "Ask anything, documents, voice, photos")
    paid_state = gr.State(False)
    admin_state = gr.State(False)
    chat_id_state = gr.State("")
    with gr.Tab("All"):
        chatbot = gr.Chatbot(
            elem_id="chatbot",
            elem_classes="chatbot",
            show_label=False)
        with gr.Row(elem_id="input-row"):
            msg = gr.Textbox(label="Ask",
                placeholder="Type here...",
                scale=4, container=False)
            ask_btn = gr.Button("Ask",
                variant="primary", scale=1,
                elem_id="ask-btn")
        chat_st = gr.Textbox(label="Status",
            value="Login to save",
            container=False,
            elem_id="status-box")
    with gr.Tab("Login"):
        gr.Markdown("### Login to save")
        user_in = gr.Textbox(label="Username")
        pin_in = gr.Textbox(label="PIN",
            type="password")
        login_btn = gr.Button("Login")
        hist_drop = gr.Dropdown(
            label="My Chats", choices=[],
            interactive=True)
        new_btn = gr.Button("New Chat")
        save_st = gr.Textbox(label="Status",
            value="Login to save")
    login_btn.click(get_list,
        [user_in, pin_in],
        [hist_drop, save_st])
    new_btn.click(new_chat,
        [user_in, pin_in],
        [chatbot, chat_id_state, chat_st])
    hist_drop.change(load_chat,
        [hist_drop, user_in, pin_in,
         chat_id_state],
        [chatbot, chat_id_state, chat_st])
    msg.submit(chat_fn,
        [msg, chatbot, user_in, pin_in,
         chat_id_state],
        [chatbot, msg, chat_id_state, chat_st])
    ask_btn.click(chat_fn,
        [msg, chatbot, user_in, pin_in,
         chat_id_state],
        [chatbot, msg, chat_id_state, chat_st])
    with gr.Tab("Realistic Photo"):
        inp = gr.Textbox(
            label="Describe photo")
        out = gr.Textbox(label="Result")
        img = gr.Image(label="Your Photo")
        gr.Button("Generate").click(
            real_image, inp, [out, img])
    with gr.Tab("Document"):
        file = gr.File(
            label="Upload PDF, TXT, JPG, PNG",
            file_types=[".pdf", ".txt",
                ".jpg", ".jpeg", ".png", ".webp"])
        q = gr.Textbox(
            label="Question - empty = answer all")
        doc_out = gr.Textbox(label="Answer",
            lines=10)
        gr.Button("Ask").click(
            doc_fn, [file, q], doc_out)
    with gr.Tab("Audio / Voice"):
        aud_in = gr.Audio(type="filepath",
            label="Upload voice")
        q2 = gr.Textbox(label="Question")
        aud_out = gr.Textbox(label="Answer",
            lines=8)
        aud_reply = gr.Audio(
            label="Voice Reply")
        gr.Button("Listen").click(audio_fn,
            [aud_in, q2], [aud_out, aud_reply])
    with gr.Tab("Pay"):
        email = gr.Textbox(label="Email")
        plan = gr.Radio(
            ["Logo GH5", "Video GH10"],
            value="Logo GH5", label="Plan")
        pay_out = gr.Textbox(
            label="Pay Link", lines=3)
        ref_in = gr.Textbox(
            label="Paste Reference")
        status = gr.Textbox(label="Status",
            value="Not paid")
        ref_holder = gr.Textbox(label="Ref",
            visible=False)
        gr.Button("Get Pay Link").click(
            start_pay, [email, plan],
            [pay_out, ref_holder])
        gr.Button("I Have Paid").click(
            verify_pay, [ref_in, plan],
            [pay_out, paid_state, status])
    with gr.Tab("Logo GH5"):
        logo_in = gr.Textbox(
            label="Describe logo")
        logo_out = gr.Textbox(label="Result")
        logo_img = gr.Image(label="Your Logo")
        gr.Button("Generate Logo").click(
            logo_fn,
            [logo_in, paid_state, status],
            [logo_out, logo_img])
    with gr.Tab("Video GH10"):
        vid_in = gr.Textbox(
            label="Describe video")
        vid_out = gr.Textbox(label="Result")
        vid_img = gr.Image(label="Thumbnail")
        gr.Button("Generate Video").click(
            video_fn, [vid_in, paid_state],
            [vid_out, vid_img])
    with gr.Tab("Admin"):
        adm_pw_in = gr.Textbox(
            label="Admin Password",
            type="password")
        adm_out = gr.Textbox(
            label="Dashboard", lines=8)
        gr.Button("Unlock Admin").click(
            admin_login, adm_pw_in,
            [adm_out, admin_state])
        adm_ref = gr.Textbox(
            label="Ref to approve")
        adm_plan = gr.Radio(
            ["Logo GH5", "Video GH10"],
            value="Logo GH5", label="Plan")
        adm_m_out = gr.Textbox(label="Result")
        gr.Button("Approve").click(adm,
            [adm_ref, adm_plan, admin_state],
            adm_m_out)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    print("Starting on port", port)
    demo.launch(server_name="0.0.0.0",
        server_port=port, css=COLOR_CSS)

