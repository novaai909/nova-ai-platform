import os, time, json, hmac, ast, random, socket, ipaddress
import operator as op
from urllib.parse import urlparse, urljoin, quote
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="NOVA AI", page_icon="🦋", layout="wide")

def secret(key, default=""):
    try: return st.secrets.get(key, os.getenv(key, default))
    except Exception: return os.getenv(key, default)

GEMINI_KEY = secret("GEMINI_API_KEY")
OPENAI_KEY = secret("OPENAI_API_KEY")
TAVILY_KEY = secret("TAVILY_API_KEY")
VOICE_TOKEN = secret("NOVA_VOICE_ACCESS_TOKEN")
APP_PASSWORD = secret("NOVA_APP_PASSWORD")  # optional: locks the whole app
VOICE_URL = "wss://nova-ai-live-voice.onrender.com/ws"
TEXT_MODEL = secret("GEMINI_MODEL", "gemini-3.8-flash")
IMAGE_MODELS = [secret("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")]

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html,body,[class*="css"]{font-family:Inter,sans-serif}
.stApp{background:radial-gradient(ellipse at 20% 0%,#2a2060 0%,#12132b 45%,#0a0b17 100%);color:#f5f5ff}
header[data-testid="stHeader"]{background:transparent}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#1a1840,#0f1022);border-right:1px solid #3a3566}
.sb-logo{text-align:center;font-size:54px;line-height:1.1;margin:4px 0 14px}
.sb-logo span{filter:drop-shadow(0 0 14px #9b7cff)}
.sb-logo b{display:block;font-size:20px;letter-spacing:2px;color:#e9e1ff}
[data-testid="stSidebar"] div[role="radiogroup"]{gap:2px}
[data-testid="stSidebar"] div[role="radiogroup"] label{padding:9px 12px;border-radius:12px;width:100%;cursor:pointer;border:1px solid transparent}
[data-testid="stSidebar"] div[role="radiogroup"] label>div:first-child{display:none}
[data-testid="stSidebar"] div[role="radiogroup"] label:hover{background:rgba(120,100,220,.18)}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked){background:linear-gradient(90deg,rgba(111,76,210,.55),rgba(65,111,198,.35));border-color:#8f7bff}
.credit{font-size:12px;color:#b9b4e6;text-align:center;margin-top:10px}
.ph{display:flex;align-items:center;gap:14px;padding:14px 20px;border:1px solid #3d3870;border-radius:22px;background:linear-gradient(120deg,rgba(111,76,210,.22),rgba(35,96,177,.12));margin-bottom:18px}
.ph-b{font-size:38px;filter:drop-shadow(0 0 10px #9b7cff)}
.ph-t{font-size:26px;font-weight:700;color:#f0eaff}
.ph-s{color:#b9b8d8;font-size:14px}
.av{margin-left:auto;width:42px;height:42px;border-radius:50%;background:linear-gradient(135deg,#8b5cf6,#3b82f6);display:flex;align-items:center;justify-content:center;font-weight:700}
.hero{display:flex;align-items:center;justify-content:center;gap:28px;padding:10px 0 4px;flex-wrap:wrap}
.hero-b{font-size:clamp(110px,18vw,190px);line-height:1;animation:shine 1.6s ease-in-out infinite alternate}
.hero h1{margin:0;font-size:clamp(46px,9vw,92px);font-weight:800;color:#fff;text-shadow:0 0 30px #8f7bff}
.hero h2{margin:0;font-size:clamp(20px,3.5vw,32px);font-weight:500;color:#dcd3ff}
.hero p{font-size:clamp(15px,2.5vw,20px);color:#e6e0ff;letter-spacing:1px;margin:10px 0 0}
[data-testid="stForm"]{border:2px solid #9b8cff;border-radius:40px;padding:8px 14px;background:#0f1020;box-shadow:0 0 28px rgba(143,123,255,.55)}
[data-testid="stForm"] input{background:transparent!important;font-size:18px}
.sc,.nc{border:1px solid rgba(143,134,222,.35);border-radius:20px;background:linear-gradient(145deg,rgba(45,40,90,.8),rgba(18,18,40,.9));padding:18px 12px;text-align:center;box-shadow:0 0 18px rgba(111,76,210,.25)}
.sc{font-size:30px}
.sc b,.nc b{display:block;font-size:17px;color:#fff;margin-top:4px}
.sc span,.nc span{display:block;font-size:13px;color:#b8b9d6}
.nc{min-height:150px;margin-bottom:6px}
.ni{font-size:42px;line-height:1.2}
.ph-box{height:340px;border:1px dashed #6860a5;border-radius:22px;display:flex;align-items:center;justify-content:center;color:#b8b9d6;background:rgba(30,28,60,.5)}
.stButton>button,[data-testid="stFormSubmitButton"]>button{border-radius:14px;border:1px solid #7a6fd0;background:linear-gradient(90deg,#7c5cf0,#4a7be0);color:#fff;font-weight:600}
[class*="st-key-del_"] button{background:#e11d48!important;border-color:#e11d48!important}
.stTextArea textarea,.stTextInput input,.stSelectbox div[data-baseweb="select"]{background:#18192b!important;color:#fff!important}
[data-testid="stChatMessage"]{background:transparent}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]){flex-direction:row-reverse}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"]{background:#8b5cf6;border-radius:22px;padding:10px 18px;width:fit-content;margin-left:auto}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) [data-testid="stChatMessageContent"]{background:rgba(70,60,120,.55);border-radius:22px;padding:14px 18px}
@keyframes novaHide {0%,85%{opacity:1;visibility:visible}100%{opacity:0;visibility:hidden;pointer-events:none}}
@keyframes fly {0%{transform:translate(var(--sx),var(--sy)) rotate(0deg);opacity:0}12%{opacity:1}50%{transform:translate(var(--mx),var(--my)) rotate(var(--r))}88%{opacity:1}100%{transform:translate(var(--ex),var(--ey)) rotate(calc(var(--r)*-1));opacity:0}}
@keyframes flap {from{transform:scaleX(1)}to{transform:scaleX(.3)}}
@keyframes shine {from{filter:drop-shadow(0 0 10px #8f7bff) brightness(1);transform:scale(1)}to{filter:drop-shadow(0 0 30px #d6ccff) drop-shadow(0 0 70px #6fa8ff) brightness(1.6);transform:scale(1.1)}}
.nova-splash {position:fixed;z-index:999999;inset:0;background:radial-gradient(circle,#2d2966,#0b0c16 72%);display:flex;align-items:center;justify-content:center;flex-direction:column;gap:6px;animation:novaHide 2s forwards;pointer-events:none;overflow:hidden;}
.nova-logo {font-size:96px;line-height:1;animation:shine .9s ease-in-out infinite alternate;}
.nova-splash h1 {margin:0;font-size:clamp(48px,12vw,104px);font-weight:800;letter-spacing:6px;background:linear-gradient(90deg,#d9caff,#8fb4ff,#d9caff);-webkit-background-clip:text;background-clip:text;color:transparent;}
.nova-welcome {font-size:clamp(16px,3.5vw,26px);color:#cfc8ff;letter-spacing:2px;}
.nb {position:absolute;left:0;top:0;animation:fly var(--dur) ease-in-out var(--delay) forwards;opacity:0;font-size:var(--size);}
.nb i {display:inline-block;font-style:normal;animation:flap .22s ease-in-out infinite alternate;}
</style>""", unsafe_allow_html=True)

def splash_html():
    rnd = random.Random(11)
    p = lambda: rnd.randint(-10, 105)
    flies = "".join(
        f'<span class="nb" style="--sx:{p()}vw;--sy:{p()}vh;--mx:{p()}vw;--my:{p()}vh;--ex:{p()}vw;--ey:{p()}vh;'
        f'--r:{rnd.randint(-40,40)}deg;--dur:{rnd.uniform(1.3,1.7):.2f}s;--delay:{rnd.uniform(0,.3):.2f}s;--size:{rnd.randint(20,36)}px"><i>🦋</i></span>'
        for _ in range(36))
    return ('<div class="nova-splash"><div class="nova-logo">♾️</div><h1>NOVA AI</h1>'
            f'<div class="nova-welcome">Welcome to NOVA AI</div>{flies}</div>')

# Entry screen: 2 seconds, once per session, then the dashboard is visible.
if not st.session_state.get("splash_done"):
    st.markdown(splash_html(), unsafe_allow_html=True)
    st.session_state.splash_done = True

if APP_PASSWORD and not st.session_state.get("authed"):
    st.markdown("### ♾️ NOVA AI")
    pw = st.text_input("Password", type="password")
    if st.button("Enter"):
        if hmac.compare_digest(pw, APP_PASSWORD): st.session_state.authed = True; st.rerun()
        else: st.error("Wrong password.")
    st.stop()

@st.cache_resource
def gemini_client():
    if not GEMINI_KEY: return None
    try:
        from google import genai
        return genai.Client(api_key=GEMINI_KEY)
    except Exception: return None

@st.cache_resource
def openai_client():
    if not OPENAI_KEY: return None
    try:
        from openai import OpenAI
        return OpenAI(api_key=OPENAI_KEY)
    except Exception: return None

@st.cache_data(ttl=3600, show_spinner=False)
def discover(kind):
    """Ask Google which models this key can really use (fixes 'model not found' errors)."""
    gc, out = gemini_client(), []
    if not gc: return out
    bad = ("tts", "live", "audio", "embed", "thinking", "robotics", "computer")
    try:
        for m in gc.models.list():
            n = (getattr(m, "name", "") or "").replace("models/", "")
            if "generateContent" not in (getattr(m, "supported_actions", None) or []): continue
            ok = ("image" in n) if kind == "image" else ("flash" in n and "image" not in n)
            if ok and not any(b in n for b in bad): out.append(n)
    except Exception: pass
    return sorted(out, reverse=True)[:4]

def short(e): return " ".join(str(e).split())[:220]

def ai_response(prompt, system="You are NOVA AI, a helpful, accurate assistant."):
    gc, errs = gemini_client(), []
    if gc:
        models, i, extended = [TEXT_MODEL], 0, False
        while i < len(models):
            m = models[i]; i += 1
            for attempt in range(2):
                try:
                    r = gc.models.generate_content(model=m, contents=f"{system}\n\n{prompt}")
                    if getattr(r, "text", None): return r.text
                    errs.append(f"{m}: empty reply"); break
                except Exception as e:
                    if ("503" in str(e) or "UNAVAILABLE" in str(e)) and attempt == 0: time.sleep(2); continue
                    errs.append(f"{m}: {short(e)}"); break
            if not extended:  # first model failed: also try other models this key can use
                extended = True; models += [x for x in discover("text") if x not in models]
    else: errs.append("Gemini key is not set.")
    oc = openai_client()
    if oc:
        try:
            resp = oc.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"system","content":system},{"role":"user","content":prompt}])
            return resp.choices[0].message.content or ""
        except Exception as e: errs.append(f"OpenAI: {short(e)}")
    hint = " The free Gemini quota may be used up: wait a while, or turn on billing in Google AI Studio." if any("429" in e for e in errs) else ""
    return "NOVA could not answer right now." + hint + "\n\nDetails:\n" + "\n".join(f"- {e}" for e in errs)

def generate_image(prompt, style, ratio):
    full, img, errs, note = f"{prompt}. Style: {style}. Aspect ratio {ratio}.", None, [], ""
    gc = gemini_client()
    if gc:
        for m in list(dict.fromkeys(IMAGE_MODELS + discover("image"))):
            try:
                res = gc.models.generate_content(model=m, contents=full, config={"response_modalities": ["TEXT", "IMAGE"]})
                for p in res.candidates[0].content.parts:
                    d = getattr(p, "inline_data", None)
                    if d and d.data: img = d.data; break
                if img: break
            except Exception as e:
                errs.append(f"{m}: {short(e)}")
                if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e): break  # quota problem: other Gemini models will fail too
    if not img:  # free backup image service
        try:
            import requests
            w, h = {"1:1":(1024,1024), "16:9":(1344,768), "9:16":(768,1344), "4:3":(1152,864), "3:4":(864,1152)}[ratio]
            r = requests.get(f"https://image.pollinations.ai/prompt/{quote(full)}", params={"width": w, "height": h, "nologo": "true"}, timeout=90)
            r.raise_for_status()
            if r.headers.get("content-type", "").startswith("image"):
                img, note = r.content, "Made by the free backup image service (Gemini image quota is not available)."
        except Exception as e: errs.append(f"Backup service: {short(e)}")
    if img:
        st.session_state.last_image = img; st.image(img)
        if note: st.caption(note)
    else: st.error("Image could not be made right now.\n\n" + "\n".join(f"- {e}" for e in errs))

def controls(answer, key, deletable=False):
    safe = json.dumps(str(answer)).replace("</", "<\\/")
    c = st.columns([1.4, .5, .5, .5, 6])
    with c[0]:
        components.html(f'''<style>body{{margin:0}}button{{width:40px;height:40px;border-radius:50%;border:0;color:#fff;font-size:18px;cursor:pointer;background:#7b5cf0;margin-right:6px}}</style>
        <button title="Read aloud" onclick='speechSynthesis.cancel();speechSynthesis.speak(new SpeechSynthesisUtterance({safe}))'>🔊</button><button title="Copy" onclick='navigator.clipboard.writeText({safe})'>📋</button>''', height=46)
    if deletable and c[1].button("✕", key=f"del_{key}"):
        st.session_state.chat_history.pop(key); st.rerun()
    if c[2].button("👍", key=f"like_{key}"): st.toast("Thanks for your feedback!")
    if c[3].button("👎", key=f"dislike_{key}"): st.toast("Feedback noted")

def show_answer(text, key="answer"):
    st.markdown(text); controls(text, key)

# Safe calculator: parses the expression instead of using eval.
_OPS = {ast.Add:op.add, ast.Sub:op.sub, ast.Mult:op.mul, ast.Div:op.truediv, ast.Mod:op.mod,
        ast.FloorDiv:op.floordiv, ast.Pow:op.pow, ast.USub:op.neg, ast.UAdd:op.pos}
def safe_eval(n):
    if isinstance(n, ast.Expression): return safe_eval(n.body)
    if isinstance(n, ast.Constant) and type(n.value) in (int, float): return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
        l, r = safe_eval(n.left), safe_eval(n.right)
        if isinstance(n.op, ast.Pow) and (abs(r) > 100 or abs(l) > 1e6): raise ValueError("Power is too large.")
        return _OPS[type(n.op)](l, r)
    if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS: return _OPS[type(n.op)](safe_eval(n.operand))
    raise ValueError("Only basic arithmetic is supported.")

# Website Reader safety: block private/internal addresses.
def is_public_url(url):
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname: return False
    try: infos = socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80))
    except socket.gaierror: return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified: return False
    return True

def safe_get(url, hops=3):
    import requests
    for _ in range(hops + 1):
        if not is_public_url(url): raise ValueError("This URL is not allowed.")
        r = requests.get(url, timeout=15, headers={"User-Agent":"Mozilla/5.0"}, allow_redirects=False)
        if r.status_code in (301, 302, 303, 307, 308): url = urljoin(url, r.headers.get("Location", "")); continue
        r.raise_for_status(); return r
    raise ValueError("Too many redirects.")

TOOLS = {"AI Chat":("💬","Smart conversations"), "PDF Assistant":("📄","Summarize & Ask"), "Writing Studio":("✍️","Create with ease"),
         "My Notes":("📝","Save your ideas"), "Calculator":("🧮","Quick & Easy"), "NOVA Voice":("🎙️","Talk & Listen"),
         "Web Search":("🔍","Find & Summarize"), "Translator":("🌐","Break language barriers"), "Study Mode":("🎓","Learn smarter"),
         "Website Reader":("📖","Read web pages"), "Coding Lab":("💻","Explain & Debug"), "Image Generator":("🎨","Turn imagination into art")}
PAGES = ["Home", "All Tools"] + list(TOOLS)
ICON = {"Home": "🏠", "All Tools": "🧩", **{k: v[0] for k, v in TOOLS.items()}}
META = {"All Tools": ("NOVA AI Tools", "Explore powerful features"), "AI Chat": ("NOVA AI Chat", "Chat, Ask, Learn..."),
        "Image Generator": ("NOVA AI Image Generator", "Turn your ideas into stunning visuals")}

st.session_state.setdefault("chat_history", [])
if "goto" in st.session_state: st.session_state.page = st.session_state.pop("goto")
def go(n): st.session_state.goto = n

with st.sidebar:
    st.markdown('<div class="sb-logo"><span>🦋</span><b>NOVA AI</b></div>', unsafe_allow_html=True)
    page = st.radio("Menu", PAGES, key="page", format_func=lambda n: f"{ICON[n]}  {n}", label_visibility="collapsed")
    st.divider()
    with st.expander("❤️ Feedback"):
        fb = st.text_area("Your feedback", label_visibility="collapsed", placeholder="Tell us what to improve...")
        if st.button("Send feedback") and fb.strip():
            try:
                with open("feedback.txt", "a", encoding="utf-8") as f: f.write(fb.strip() + "\n---\n")
            except Exception: pass
            st.toast("Thanks for your feedback!")
    st.markdown('<div class="credit">Made with ❤️ by Nadeem Haider</div>', unsafe_allow_html=True)
    st.caption(("🟢 Gemini" if GEMINI_KEY else "⚪ Gemini key missing") + "  ·  " + ("🟢 OpenAI" if OPENAI_KEY else "⚪ OpenAI (optional)"))

if page != "Home":
    title, sub = META.get(page, (f"NOVA AI {page}", TOOLS.get(page, ("", ""))[1]))
    st.markdown(f'<div class="ph"><div class="ph-b">🦋</div><div><div class="ph-t">{title}</div><div class="ph-s">{sub}</div></div><div class="av">N</div></div>', unsafe_allow_html=True)

if page == "Home":
    st.markdown('<div class="hero"><div class="hero-b">🦋</div><div><h1>NOVA AI</h1><h2>Your AI Companion</h2><p>Learn &nbsp;•&nbsp; Create &nbsp;•&nbsp; Explore</p></div></div>', unsafe_allow_html=True)
    with st.form("ask", clear_on_submit=True):
        c1, c2 = st.columns([12, 1])
        q = c1.text_input("Ask", placeholder="Ask NOVA anything...", label_visibility="collapsed")
        sent = c2.form_submit_button("➤")
    if sent and q.strip():
        with st.spinner("NOVA is thinking..."): a = ai_response(q)
        st.session_state.chat_history.append((q, a)); st.session_state.goto = "AI Chat"; st.rerun()
    st.write("")
    for c, (i, t, s) in zip(st.columns(4), [("⚡","12+","Powerful Tools"), ("🚀","Smart","AI Assistant"), ("💖","Always","With You"), ("⭐","Infinite","Possibilities")]):
        c.markdown(f'<div class="sc">{i}<b>{t}</b><span>{s}</span></div>', unsafe_allow_html=True)

elif page == "All Tools":
    names = list(TOOLS)
    for r in range(0, len(names), 4):
        for c, n in zip(st.columns(4), names[r:r+4]):
            c.markdown(f'<div class="nc"><div class="ni">{ICON[n]}</div><b>{n}</b><span>{TOOLS[n][1]}</span></div>', unsafe_allow_html=True)
            c.button("Open", key=f"open_{n}", on_click=go, args=(n,), use_container_width=True)

elif page == "AI Chat":
    for i, (q, a) in enumerate(st.session_state.chat_history):
        with st.chat_message("user", avatar="🧑"): st.write(q)
        with st.chat_message("assistant", avatar="🦋"):
            st.markdown(a); controls(a, i, deletable=True)
    prompt = st.chat_input("Ask NOVA anything...")
    if prompt:
        with st.spinner("NOVA is thinking..."): a = ai_response(prompt)
        st.session_state.chat_history.append((prompt, a)); st.rerun()

elif page == "PDF Assistant":
    upload = st.file_uploader("Upload a PDF", type=["pdf"])
    if upload:
        try:
            import fitz
            doc = fitz.open(stream=upload.read(), filetype="pdf")
            text = "\n".join(p.get_text() for p in doc)
            st.caption(f"Extracted {len(text)} characters" + (" (only the first 45,000 are used)" if len(text) > 45000 else ""))
            question = st.text_area("What would you like to know about this PDF?")
            if st.button("Ask about PDF") and question:
                with st.spinner("Reading PDF..."):
                    ans = ai_response(question + "\n\nPDF contents:\n" + text[:45000], "Answer using the supplied PDF context. If the answer is absent, say so.")
                show_answer(ans, "pdf")
        except Exception as e: st.error(f"PDF reading failed: {e}")

elif page == "Writing Studio":
    task = st.selectbox("Writing task", ["Write","Rewrite","Improve grammar","Summarize","Email","Social post"])
    text_in = st.text_area("Topic or text", height=180)
    tone = st.selectbox("Tone", ["Professional","Friendly","Formal","Creative","Concise"])
    if st.button("Create writing") and text_in:
        with st.spinner("Writing..."): ans = ai_response(f"Task: {task}. Tone: {tone}. Content:\n{text_in}", "You are an expert writing assistant.")
        show_answer(ans, "writing")

elif page == "My Notes":
    st.session_state.setdefault("nova_notes", [])
    nt = st.text_input("Note title"); body = st.text_area("Note contents")
    if st.button("Save note") and (nt or body): st.session_state.nova_notes.append((nt, body)); st.success("Saved (notes last only for this session)")
    for i, (t, b) in enumerate(st.session_state.nova_notes):
        with st.expander(t or f"Note {i+1}"):
            st.write(b)
            if st.button("Delete", key=f"delnote{i}"): st.session_state.nova_notes.pop(i); st.rerun()

elif page == "Calculator":
    expr = st.text_input("Expression", placeholder="e.g. (25*4)/2")
    if st.button("Calculate") and expr:
        try:
            if len(expr) > 200: raise ValueError("Expression is too long.")
            st.success(f"Result: {safe_eval(ast.parse(expr.strip(), mode='eval'))}")
        except Exception as e: st.error(f"Invalid expression: {e}")

elif page == "NOVA Voice":
    st.info("Voice needs microphone permission and NOVA_VOICE_ACCESS_TOKEN in Streamlit Secrets.")
    if not VOICE_TOKEN: st.warning("Set NOVA_VOICE_ACCESS_TOKEN in Streamlit Secrets to connect.")
    else:
        tpl = r'''<div style="background:#191a30;color:white;padding:18px;border-radius:18px;font-family:Arial">
        <h3>🎙️ NOVA Live Voice</h3><p>Start, speak, and stop when finished.</p>
        <button id="start" style="padding:12px;border-radius:12px;background:#6550c9;color:white;border:0">Start microphone</button>
        <button id="stop" style="padding:12px;border-radius:12px;background:#444;color:white;border:0">Stop</button><p id="status">Disconnected</p><div id="transcript" style="white-space:pre-wrap"></div></div>
        <script>
        const token=__TOKEN__, wsUrl=__URL__;
        let ws,stream,ctx,proc,active=false,playAt=0;
        const status=document.getElementById('status'), transcript=document.getElementById('transcript');
        function downsample(buf,from,to){if(to>=from)return buf;const ratio=from/to,len=Math.floor(buf.length/ratio),out=new Float32Array(len);for(let i=0;i<len;i++){let s=Math.floor(i*ratio),e=Math.floor((i+1)*ratio),sum=0,n=0;for(let j=s;j<e&&j<buf.length;j++){sum+=buf[j];n++;}out[i]=sum/(n||1);}return out;}
        function b64(a){let s='';for(let i=0;i<a.length;i++)s+=String.fromCharCode(a[i]);return btoa(s);}
        function play(data,mime){try{const raw=atob(data),bytes=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);const pcm=new Int16Array(bytes.buffer),f=new Float32Array(pcm.length);for(let i=0;i<pcm.length;i++)f[i]=pcm[i]/32768;const m=(mime||'').match(/rate=(\d+)/),sr=m?parseInt(m[1]):24000,ab=ctx.createBuffer(1,f.length,sr);ab.copyToChannel(f,0);const src=ctx.createBufferSource();src.buffer=ab;src.connect(ctx.destination);playAt=Math.max(playAt,ctx.currentTime);src.start(playAt);playAt+=ab.duration;}catch(e){console.log(e);}}
        document.getElementById('start').onclick=async()=>{try{if(active)return;stream=await navigator.mediaDevices.getUserMedia({audio:true});ctx=new AudioContext();ws=new WebSocket(wsUrl+'?token='+encodeURIComponent(token));
          ws.onopen=()=>{active=true;status.textContent='Connected - speak now';const input=ctx.createMediaStreamSource(stream);proc=ctx.createScriptProcessor(4096,1,1);input.connect(proc);proc.connect(ctx.destination);
            proc.onaudioprocess=e=>{if(!active||ws.readyState!==1)return;const f=downsample(e.inputBuffer.getChannelData(0),ctx.sampleRate,16000),pcm=new Int16Array(f.length);for(let i=0;i<f.length;i++)pcm[i]=Math.max(-32768,Math.min(32767,f[i]*32767));ws.send(JSON.stringify({type:'audio',data:b64(new Uint8Array(pcm.buffer))}));};};
          ws.onmessage=e=>{try{const m=JSON.parse(e.data);if(m.type==='audio')play(m.data,m.mime_type);else if(m.type==='text')transcript.textContent+=m.data+'\n';else if(m.type==='error')status.textContent='Error: '+m.message;else if(m.type==='turn_complete')status.textContent='Turn complete';}catch(err){}};
          ws.onerror=()=>status.textContent='WebSocket connection error';ws.onclose=()=>status.textContent='Disconnected';}catch(e){status.textContent='Mic/connection error: '+e;}};
        document.getElementById('stop').onclick=()=>{active=false;try{if(proc)proc.disconnect();if(stream)stream.getTracks().forEach(t=>t.stop());if(ws&&ws.readyState===1)ws.send(JSON.stringify({type:'stop'}));if(ws)ws.close();}catch(e){}status.textContent='Stopped';};
        </script>'''
        components.html(tpl.replace("__TOKEN__", json.dumps(VOICE_TOKEN)).replace("__URL__", json.dumps(VOICE_URL)), height=300)

elif page == "Web Search":
    query = st.text_input("Search the web")
    if st.button("Search") and query:
        if not TAVILY_KEY: st.warning("Configure TAVILY_API_KEY in Secrets to enable web search.")
        else:
            try:
                from tavily import TavilyClient
                results = TavilyClient(api_key=TAVILY_KEY).search(query=query, search_depth="advanced", max_results=5)
                items = results.get("results", []); context = "\n".join(f"{x.get('title')}\n{x.get('url')}\n{x.get('content')}" for x in items)
                with st.spinner("Summarizing search results..."): ans = ai_response(f"Query: {query}\nSearch results:\n{context}", "Summarize search results and cite links inline using the URLs provided.")
                show_answer(ans, "websearch")
                for x in items: st.markdown(f"[{x.get('title','Source')}]({x.get('url','')})")
            except Exception as e: st.error(f"Search error: {e}")

elif page == "Translator":
    src = st.text_area("Text to translate")
    target = st.selectbox("Translate into", ["Hindi","English","Spanish","French","German","Japanese","Chinese","Arabic","Urdu","Other"])
    if target == "Other": target = st.text_input("Target language")
    if st.button("Translate") and src and target:
        with st.spinner("Translating..."): ans = ai_response(f"Translate this into {target}, preserve meaning and tone:\n{src}", "You are a professional translator.")
        show_answer(ans, "translation")

elif page == "Study Mode":
    mode = st.selectbox("Study activity", ["Explain a topic","Create quiz","Study plan","Flashcards"])
    topic = st.text_area("Topic / subject")
    level = st.selectbox("Level", ["Beginner","School","College","Advanced"])
    if st.button("Start learning") and topic:
        with st.spinner("Preparing learning material..."): ans = ai_response(f"{mode} for {topic}. Level: {level}. Include clear structure and examples.", "You are a supportive teacher.")
        show_answer(ans, "study")

elif page == "Website Reader":
    url = st.text_input("Website URL (https://...)")
    question = st.text_area("What should NOVA do with the page?", value="Summarize the page")
    if st.button("Read website") and url:
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(safe_get(url.strip()).text, "html.parser")
            for tag in soup(["script", "style", "nav", "footer"]): tag.decompose()
            page_text = soup.get_text(" ", strip=True)[:30000]
            with st.spinner("Reading..."): ans = ai_response(f"Task: {question}\nPage text:\n{page_text}", "You summarize and analyze website content accurately.")
            show_answer(ans, "reader")
        except Exception as e: st.error(f"Website read failed: {e}")

elif page == "Coding Lab":
    code = st.text_area("Paste code", height=240)
    task = st.selectbox("Action", ["Explain","Debug","Improve","Convert to another language"])
    extra = st.text_input("Additional instructions (optional)")
    if st.button("Run AI coding help") and code:
        with st.spinner("Analyzing code..."): ans = ai_response(f"Action: {task}\nInstructions: {extra}\nCode:\n```\n{code}\n```", "You are an experienced software engineer. Give a safe, practical answer.")
        show_answer(ans, "coding")

elif page == "Image Generator":
    L, R = st.columns(2)
    with L:
        prompt = st.text_area("Describe the image", placeholder="Describe the image....", height=130, label_visibility="collapsed")
        s1, s2 = st.columns(2)
        style = s1.selectbox("Style", ["Photorealistic","Digital art","Anime","Oil painting","3D render","Watercolor","Cinematic"])
        ratio = s2.selectbox("Ratio", ["1:1","16:9","9:16","4:3","3:4"])
        make = st.button("🎨 Generate Image", use_container_width=True)
    with R:
        if make and prompt.strip():
            with st.spinner("Generating image..."): generate_image(prompt, style, ratio)
        elif st.session_state.get("last_image"): st.image(st.session_state.last_image)
        else: st.markdown('<div class="ph-box">Your image will appear here</div>', unsafe_allow_html=True)

st.markdown("<hr><p style='text-align:center;color:#8888aa'>🦋 NOVA AI · Made with ❤️ by Nadeem Haider</p>", unsafe_allow_html=True)
