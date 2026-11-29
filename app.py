import os, time, json, hmac, ast, random, socket, ipaddress
import operator as op
from urllib.parse import urlparse, urljoin
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="NOVA AI", page_icon="♾️", layout="wide")

def secret(key, default=""):
    try: return st.secrets.get(key, os.getenv(key, default))
    except Exception: return os.getenv(key, default)

GEMINI_KEY = secret("GEMINI_API_KEY")
OPENAI_KEY = secret("OPENAI_API_KEY")
TAVILY_KEY = secret("TAVILY_API_KEY")
VOICE_TOKEN = secret("NOVA_VOICE_ACCESS_TOKEN")
APP_PASSWORD = secret("NOVA_APP_PASSWORD")  # optional: locks the whole app
VOICE_URL = "wss://nova-ai-live-voice.onrender.com/ws"
# Model names come from Secrets; the second one is a safe fallback if the first is wrong.
TEXT_MODELS = list(dict.fromkeys([secret("GEMINI_MODEL", "gemini-3.8-flash"), "gemini-2.5-flash"]))
IMAGE_MODELS = list(dict.fromkeys([secret("GEMINI_IMAGE_MODEL", "gemini-2.0-flash-preview-image-generation"), "gemini-2.5-flash-image"]))

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html,body,[class*="css"] {font-family:Inter, sans-serif;}
.stApp {background:radial-gradient(ellipse at 10% 0%,#24204d 0%,#111326 42%,#0b0c16 100%);color:#f5f5ff;}
[data-testid="stSidebar"] {background:linear-gradient(180deg,#171832,#10111e);border-right:1px solid #34345b;}
.nova-hero {padding:24px 28px;border:1px solid #45416e;border-radius:24px;background:linear-gradient(120deg,rgba(111,76,210,.25),rgba(35,96,177,.16));margin-bottom:18px;}
.nova-pill {display:inline-block;padding:5px 10px;border-radius:99px;background:#282747;color:#cfc8ff;font-size:12px;}
.stButton>button {border-radius:12px;border:1px solid #6860a5;background:linear-gradient(90deg,#6550c9,#416fc6);color:white;font-weight:600;}
.stTextArea textarea,.stTextInput input,.stSelectbox div[data-baseweb="select"] {background:#18192b!important;color:#fff!important;}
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

# Entry screen: 2 seconds, once per session (not on every rerun), then the dashboard is visible.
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

def ai_response(prompt, system="You are NOVA AI, a helpful, accurate assistant.", max_retries=3):
    """Gemini first (retries on 503/429, falls to next model on other errors); OpenAI as fallback."""
    gc = gemini_client()
    last_err = "Gemini key/client not configured."
    if gc:
        for model in TEXT_MODELS:
            for attempt in range(max_retries):
                try:
                    result = gc.models.generate_content(model=model, contents=f"{system}\n\n{prompt}")
                    txt = getattr(result, "text", None)
                    if txt: return txt
                    last_err = "Gemini returned an empty response."; break
                except Exception as e:
                    last_err = str(e)
                    if any(x in last_err for x in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED")) and attempt < max_retries-1:
                        time.sleep(2 ** (attempt+1)); continue
                    break
    oc = openai_client()
    if oc:
        try:
            resp = oc.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"system","content":system},{"role":"user","content":prompt}])
            return resp.choices[0].message.content or ""
        except Exception as e:
            last_err += f"\nOpenAI fallback: {e}"
    return f"NOVA is temporarily unable to answer. Please try again shortly.\n\nDetails: {last_err}"

def answer_controls(answer, key):
    safe = json.dumps(str(answer)).replace("</", "<\\/")
    style = "padding:7px 12px;border-radius:10px;background:#292746;color:white;border:1px solid #605a99"
    components.html(f'''<div style="display:flex;gap:8px;font-family:Arial">
    <button onclick='navigator.clipboard.writeText({safe})' style="{style}">📋 Copy</button>
    <button onclick='speechSynthesis.cancel();speechSynthesis.speak(new SpeechSynthesisUtterance({safe}))' style="{style}">🔊 Read aloud</button></div>''', height=52)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("👍 Helpful", key=f"like_{key}"): st.toast("Thanks for your feedback!")
    with c2:
        if st.button("👎 Not helpful", key=f"dislike_{key}"): st.toast("Feedback noted")

def show_answer(text, key="answer"):
    st.markdown(text); answer_controls(text, key)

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

TOOLS = {"AI Chat":"💬","PDF Assistant":"📄","Writing Studio":"✍️","My Notes":"📝","Calculator":"🧮","NOVA Voice":"🎙️",
         "AI Web Search":"🌐","Translator":"🔤","AI Study Mode":"🎓","Website Reader":"📖","Coding Lab":"💻","AI Image Generator":"🎨"}

st.markdown('<div class="nova-hero"><h1 style="margin:0;color:#e5dcff">♾️ NOVA AI</h1><p style="color:#c2c3df;margin:5px 0">Your personal AI workspace <span class="nova-pill">12 tools</span></p></div>', unsafe_allow_html=True)
with st.sidebar:
    st.markdown("# ♾️ NOVA AI"); st.caption("Your personal AI workspace")
    feature = st.radio("Workspace", list(TOOLS), format_func=lambda n: f"{TOOLS[n]} {n}")
    st.divider(); st.caption("AI providers")
    st.write("🟢 Gemini" if GEMINI_KEY else "⚪ Gemini key not configured")
    st.write("🟢 OpenAI fallback" if OPENAI_KEY else "⚪ OpenAI fallback unavailable (optional)")

if feature == "AI Chat":
    st.subheader("💬 AI Chat")
    st.session_state.setdefault("chat_history", [])
    for idx, (q, a) in enumerate(st.session_state.chat_history):
        with st.chat_message("user"): st.write(q)
        with st.chat_message("assistant"): show_answer(a, f"chat{idx}")
    prompt = st.chat_input("Ask NOVA anything...")
    if prompt:
        with st.spinner("NOVA is thinking..."): a = ai_response(prompt)
        st.session_state.chat_history.append((prompt, a)); st.rerun()

elif feature == "PDF Assistant":
    st.subheader("📄 PDF Assistant")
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

elif feature == "Writing Studio":
    st.subheader("✍️ Writing Studio")
    task = st.selectbox("Writing task", ["Write","Rewrite","Improve grammar","Summarize","Email","Social post"])
    text_in = st.text_area("Topic or text", height=180)
    tone = st.selectbox("Tone", ["Professional","Friendly","Formal","Creative","Concise"])
    if st.button("Create writing") and text_in:
        with st.spinner("Writing..."): ans = ai_response(f"Task: {task}. Tone: {tone}. Content:\n{text_in}", "You are an expert writing assistant.")
        show_answer(ans, "writing")

elif feature == "My Notes":
    st.subheader("📝 My Notes")
    st.session_state.setdefault("nova_notes", [])
    with st.form("notes_form"):
        nt = st.text_input("Note title"); body = st.text_area("Note contents")
        save = st.form_submit_button("Save note")
    if save and (nt or body): st.session_state.nova_notes.append((nt, body)); st.success("Saved (notes last only for this session)")
    for i, (t, b) in enumerate(st.session_state.nova_notes):
        with st.expander(t or f"Note {i+1}"):
            st.write(b)
            if st.button("Delete", key=f"del{i}"): st.session_state.nova_notes.pop(i); st.rerun()

elif feature == "Calculator":
    st.subheader("🧮 Calculator")
    expr = st.text_input("Expression", placeholder="e.g. (25*4)/2")
    if st.button("Calculate") and expr:
        try:
            if len(expr) > 200: raise ValueError("Expression is too long.")
            st.success(f"Result: {safe_eval(ast.parse(expr.strip(), mode='eval'))}")
        except Exception as e: st.error(f"Invalid expression: {e}")

elif feature == "NOVA Voice":
    st.subheader("🎙️ NOVA Voice")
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

elif feature == "AI Web Search":
    st.subheader("🌐 AI Web Search")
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

elif feature == "Translator":
    st.subheader("🔤 Translator")
    src = st.text_area("Text to translate")
    target = st.selectbox("Translate into", ["Hindi","English","Spanish","French","German","Japanese","Chinese","Arabic","Urdu","Other"])
    if target == "Other": target = st.text_input("Target language")
    if st.button("Translate") and src and target:
        with st.spinner("Translating..."): ans = ai_response(f"Translate this into {target}, preserve meaning and tone:\n{src}", "You are a professional translator.")
        show_answer(ans, "translation")

elif feature == "AI Study Mode":
    st.subheader("🎓 AI Study Mode")
    mode = st.selectbox("Study activity", ["Explain a topic","Create quiz","Study plan","Flashcards"])
    topic = st.text_area("Topic / subject")
    level = st.selectbox("Level", ["Beginner","School","College","Advanced"])
    if st.button("Start learning") and topic:
        with st.spinner("Preparing learning material..."): ans = ai_response(f"{mode} for {topic}. Level: {level}. Include clear structure and examples.", "You are a supportive teacher.")
        show_answer(ans, "study")

elif feature == "Website Reader":
    st.subheader("📖 Website Reader")
    url = st.text_input("Website URL (https://...)")
    question = st.text_area("What should NOVA do with the page?", value="Summarize the page")
    if st.button("Read website") and url:
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(safe_get(url.strip()).text, "html.parser")
            for tag in soup(["script", "style", "nav", "footer"]): tag.decompose()
            page = soup.get_text(" ", strip=True)[:30000]
            with st.spinner("Reading..."): ans = ai_response(f"Task: {question}\nPage text:\n{page}", "You summarize and analyze website content accurately.")
            show_answer(ans, "reader")
        except Exception as e: st.error(f"Website read failed: {e}")

elif feature == "Coding Lab":
    st.subheader("💻 Coding Lab")
    code = st.text_area("Paste code", height=240)
    task = st.selectbox("Action", ["Explain","Debug","Improve","Convert to another language"])
    extra = st.text_input("Additional instructions (optional)")
    if st.button("Run AI coding help") and code:
        with st.spinner("Analyzing code..."): ans = ai_response(f"Action: {task}\nInstructions: {extra}\nCode:\n```\n{code}\n```", "You are an experienced software engineer. Give a safe, practical answer.")
        show_answer(ans, "coding")

elif feature == "AI Image Generator":
    st.subheader("🎨 AI Image Generator")
    prompt = st.text_area("Describe your image")
    if st.button("Generate image") and prompt:
        gc = gemini_client()
        if not gc: st.warning("Set GEMINI_API_KEY in Streamlit Secrets.")
        else:
            found, err = False, ""
            with st.spinner("Generating image..."):
                for model in IMAGE_MODELS:
                    try:
                        result = gc.models.generate_content(model=model, contents=prompt, config={"response_modalities": ["TEXT", "IMAGE"]})
                        for part in result.candidates[0].content.parts:
                            if getattr(part, "inline_data", None): st.image(part.inline_data.data); found = True
                            elif getattr(part, "text", None): st.write(part.text)
                        if found: break
                    except Exception as e: err = str(e)
            if not found: st.error(f"Image generation failed. {err}" if err else "The model returned no image in this response.")

st.markdown("<hr><p style='text-align:center;color:#8888aa'>♾️ NOVA AI · Built for creativity and productivity</p>", unsafe_allow_html=True)
