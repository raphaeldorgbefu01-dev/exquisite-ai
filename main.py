import os
import requests
import gradio as gr
from openai import OpenAI
from gtts import gTTS
import tempfile
import urllib.parse
import json
import hashlib
import time
import uuid
import base64

groq_key = os.getenv("GROQ_API_KEY")
pay_key = os.getenv("PAYSTACK_SECRET_KEY")
admin_pw = os.getenv("ADMIN_PASSWORD")
if not groq_key: groq_key = "dummy_key"
if not pay_key: pay_key = "dummy"
if not admin_pw: admin_pw = "admin123"
client = OpenAI(api_key=groq_key, base_url="https://api.groq.com/openai/v1")
SYS = "You are Exquisite AI."
PAID = {}
CHAT_FILE = "exquisite_chats.json"
AT = chr(64)

def load_all():
    if not os.path.exists(CHAT_FILE): return {}
    try:
        with open(CHAT_FILE, "r") as f: return json.load(f)
    except: return {}

def save_all(d):
    try:
        with open(CHAT_FILE, "w") as f: json.dump(d, f)
    except: pass

def user_key(u, p):
    return hashlib.sha256((u.strip().lower()+"|"+p.strip()).encode()).hexdigest()[:16]

def get_list(u, p):
    if not u or not p: return gr.update(choices=[]), "Login"
    k = user_key(u, p); chats = load_all().get(k, {})
    items = sorted(chats.items(), key=lambda x: x[1].get("updated",0), reverse=True)
    ch = [c.get("title","Chat")[:30]+" | "+cid for cid,c in items]
    return gr.update(choices=ch), f"Welcome {u} Chats: {len(ch)}"

def load_chat(sel, u, p, cur):
    if not sel or not u or not p: return [], cur, "Select chat"
    cid = sel.split(" | ")[-1]
    chat = load_all().get(user_key(u,p), {}).get(cid, {})
    return chat.get("history",[]), cid, "Opened: "+chat.get("title","Chat")

def new_chat(u, p):
    cid = str(uuid.uuid4())[:8]
    if u and p:
        k=user_key(u,p); d=load_all(); d.setdefault(k,{})[cid]={"title":"New","history":[],"updated":time.time()}; save_all(d)
    return [], cid, "New chat"

def save_chat(u, p, cid, hist):
    if not u or not p or not hist: return cid
    k=user_key(u,p); d=load_all(); d.setdefault(k,{})
    if not cid: cid=str(uuid.uuid4())[:8]
    title="New Chat"
    for h in hist:
        if isinstance(h,dict) and h.get("role")=="user":
            title=str(h.get("content",""))[:40]; break
    d[k][cid]={"title":title,"history":hist,"updated":time.time()}; save_all(d); return cid

def ask_ai(prompt, hist):
    msgs=[{"role":"system","content":SYS}]
    for h in hist[-6:]:
        if isinstance(h,dict) and h.get("role") in ["user","assistant"]:
            msgs.append({"role":h["role"],"content":str(h.get("content",""))})
    msgs.append({"role":"user","content":prompt})
    for m in ["llama-3.1-8b-instant","openai/gpt-oss-120b"]:
        try:
            r=client.chat.completions.create(model=m,messages=msgs)
            return r.choices[0].message.content
        except: continue
    return "Error, try again"

def chat_fn(msg, hist, u, p, cid):
    if not msg: return hist,"",cid,"Type"
    hist=hist or []
    reply=ask_ai(msg,hist)
    hist.append({"role":"user","content":msg})
    hist.append({"role":"assistant","content":reply})
    nid=save_chat(u,p,cid,hist)
    return hist,"",nid,("Saved" if u and p else "Login to save")

def real_image(prompt):
    if not prompt: return "Type",None
    url="https://image.pollinations.ai/prompt/"+urllib.parse.quote(prompt)+"?width=1024&height=1024"
    try:
        r=requests.get(url,timeout=30)
        tmp=tempfile.NamedTemporaryFile(delete=False,suffix=".jpg"); tmp.write(r.content); tmp.close()
        return "Image: "+prompt,tmp.name
    except: return "Image error",None

def ocr_image(path):
    try:
        from PIL import Image
        import pytesseract
        img=Image.open(path)
        if img.mode in ("RGBA","P"): img=img.convert("RGB")
        w,h=img.size
        if w<2000: img=img.resize((w*2,h*2))
        txt=pytesseract.image_to_string(img.convert("L")).strip()
        if txt and len(txt)>20: return txt
        return pytesseract.image_to_string(img).strip()
    except: return ""

def doc_fn(file,q):
    if
