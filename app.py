import os
import io
import ast
import json
import math
import operator
import base64
import html
import requests
import streamlit as st
import streamlit.components.v1 as components

from google import genai
from google.genai import types

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

# ---------------- PAGE ----------------
st.set_page_config(page_title="NOVA AI", page_icon="🦋", layout="wide")

st.markdown("""
<style>
:root { color-scheme: dark; }
.stApp {
  background:
    radial-gradient(circle at 12% 8%, rgba(115,70,220,.28), transparent 30%),
    radial-gradient(circle at 90% 18%, rgba(0,180,255,.18), transparent 28%),
    linear-gradient(135deg,#080b1d 0%,#12102d 52%,#081c32 100%);
  color:#f7f5ff;
}
[data-testid="stHeader"] { background:transparent; }
[data-testid="stSidebar"] {
  background:linear-gradient(180deg,#11132e,#101d35);
  border-right:1px solid rgba(170,130,255,.22);
}
.block-container { padding-top:1.6rem; max-width:1450px; }
h1,h2,h3 { color:#f5edff !important; }
.nova-hero {
  padding:26px 28px; border-radius:24px; margin-bottom:20px;
  background:linear-gradient(115deg,rgba(104,55,190,.30),rgba(20,145,210,.18));
  border:1px solid rgba(180,145,255,.35);
  box-shadow:0 12px 40px rgba(0,0,0,.22), inset 0 0 28px rgba(130,90,255,.08);
}
.nova-kicker { color:#a9dfff; letter-spacing:3px; font-size:12px; font-weight:700; }
.nova-title { font-size:clamp(32px,5vw,54px); font-weight:900; line-height:1.1;
  background:linear-gradient(90deg,#fff,#c8a7ff,#7be4ff);
  -webkit-background-clip:text; background-clip:text; color:transparent; }
.nova-sub { color:#c8c5e5; margin-top:8px; }
div.stButton > button, .stDownloadButton button {
  border-radius:13px; min-height:42px; font-weight:650;
  border:1px solid rgba(176,145,255,.35);
  background:linear-gradient(100deg,#5632a5,#176c9b); color:white;
}
div.stButton > button:hover { border-color:#bca0ff; color:white; }
[data-testid="stChatMessage"] {
  background:rgba(29,31,66,.62); border:1px solid rgba(150,130,230,.18);
  border-radius:18px; padding:12px;
}
div[data-testid="stExpander"] {
  border:1px solid rgba(150,130,230,.22); border-radius:14px;
}
.stTextInput input, .stTextArea textarea {
  background:rgba(12,17,42,.8); color:#fff; border-radius:12px;
}
hr { border-color:rgba(160,140,230,.2); }
.small-muted { color:#aaa9c9; font-size:13px; }
</style>
""", unsafe_allow_html=True)

# 2-second butterfly intro; reruns are intentionally avoided by session flag.
if "nova_intro_seen" not in st.session_state:
    st.session_state.nova_intro_seen = True
    components.html("""
    <div id="nova-intro">
      <div class="swarm" id="swarm"></div>
      <div class="intro-center"><div class="big-butterfly">🦋</div>
        <div class="brand">NOVA AI</div><div class="tag">YOUR INTELLIGENT COMPANION</div>
      </div>
    </div>
    <style>
      #nova-intro{position:fixed;inset:0;z-index:999999;background:
      radial-gradient(circle at 50% 50%,#30205d,#10142f 55%,#061426);
      display:grid;place-items:center;animation:vanish 2.2s ease forwards;pointer-events:none}
      .intro-center{text-align:center;color:white;z-index:2}
      .big-butterfly{font-size:76px;filter:drop-shadow(0 0 22px #a77aff);animation:float 1.5s ease-in-out infinite}
      .brand{font-size:clamp(38px,8vw,64px);font-weight:900;letter-spacing:5px;
      text-shadow:0 0 25px #a879ff}
      .tag{font-size:11px;letter-spacing:4px;color:#a9ddff;margin-top:8px}
      .fly{position:absolute;left:var(--x);top:var(--y);font-size:var(--s);
      animation:flyby var(--d) ease-in-out infinite alternate;filter:drop-shadow(0 0 7px #a879ff)}
      @keyframes vanish{0%,72%{opacity:1}100%{opacity:0;visibility:hidden}}
      @keyframes float{50%{transform:translateY(-13px) rotate(8deg)}}
      @keyframes flyby{from{transform:translate(-25px,25px) rotate(-20deg)}
      to{transform:translate(35px,-45px) rotate(25deg)}}
    </style>
    <script>
      const swarm=document.getElementById('swarm');
      const glyphs=['🦋','🦋','🦋','💠','🦋'];
      for(let i=0;i<30;i++){let e=document.createElement('span');e.className='fly';
      e.textContent=glyphs[i%glyphs.length];e.style.setProperty('--x',Math.random()*96+'%');
      e.style.setProperty('--y',Math.random()*92+'%');e.style.setProperty('--s',(13+Math.random()*19)+'px');
      e.style.setProperty('--d',(1.5+Math.random()*3)+'s');e.style.animationDelay=(-Math.random()*3)+'s';swarm.appendChild(e);}
    </script>
    """, height=0)

st.markdown("""
<div class="nova-hero">
 <div class="nova-kicker">WELCOME TO YOUR AI WORKSPACE</div>
 <div class="nova-title">🦋 NOVA AI</div>
 <div class="nova-sub">Think brighter. Create faster. Explore further.</div>
</div>
""", unsafe_allow_html=True)

# ---------------- SECRETS / CLIENTS ----------------
def get_secret(name, default=""):
    try:
        return st.secrets.get(name, os.getenv(name, default))
    except Exception:
        return os.getenv(name, default)

gemini_key = get_secret("GEMINI_API_KEY")
openai_key = get_secret("OPENAI_API_KEY")
tavily_key = get_secret("TAVILY_API_KEY")

if not gemini_key:
    gemini_key = st.sidebar.text_input("Gemini API key", type="password")
if not openai_key:
    openai_key = st.sidebar.text_input("OpenAI fallback key", type="password")
if not tavily_key:
    tavily_key = st.sidebar.text_input("Tavily search key", type="password")

gc = None
if gemini_key:
    try:
        gc = genai.Client(api_key=gemini_key)
    except Exception as e:
        st.sidebar.error(f"Gemini client error: {e}")

oc = None
if openai_key and OpenAI:
    try:
        oc = OpenAI(api_key=openai_key)
    except Exception as e:
        st.sidebar.error(f"OpenAI client error: {e}")

def get_gemini_models():
    fallback = ["gemini-3.8-flash", "gemini-3.8-pro"]
    if not gc:
        return fallback
    try:
        names = []
        for item in gc.models.list():
            name = getattr(item, "name", "") or ""
            actions = getattr(item, "supported_actions", None) or []
            if name and (not actions or "generateContent" in actions):
                names.append(name.replace("models/", ""))
        return sorted(set(names)) or fallback
    except Exception:
        return fallback

model_options = get_gemini_models()
preferred = "gemini-3.8-flash"
selected_model = st.sidebar.selectbox(
    "Gemini model", model_options,
    index=model_options.index(preferred) if preferred in model_options else 0
)

def ask_nova(prompt, model=None):
    """Gemini first, OpenAI fallback if Gemini errors or returns no text."""
    gemini_error = None
    if gc:
        try:
            result = gc.models.generate_content(
                model=model or selected_model, contents=prompt
            )
            if getattr(result, "text", None):
                return result.text
            gemini_error = "Gemini returned an empty response."
        except Exception as e:
            gemini_error = str(e)
    if oc:
        try:
            result = oc.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": str(prompt)}]
            )
            return result.choices[0].message.content or "No text response."
        except Exception as e:
            st.error(f"OpenAI fallback failed: {e}")
    if gemini_error:
        st.error(f"Gemini failed: {gemini_error}")
    if not gc and not oc:
        st.error("Add GEMINI_API_KEY (and optionally OPENAI_API_KEY) in Streamlit Secrets.")
    return None

# ---------------- SESSION ----------------
defaults = {
    "feedback_log": [], "nova_notes": [], "chat_history": [],
    "answers": {}, "generated_image_bytes": None, "search_results": []
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

def answer_controls(answer, key, lang="auto"):
    """Four controls displayed directly below each assistant answer."""
    safe = json.dumps(str(answer), ensure_ascii=True)
    safe_lang = json.dumps(lang)
    a, b, c, d = st.columns(4)
    with a:
        components.html(f"""
        <button style="width:100%;height:42px;border:0;border-radius:11px;
        background:#5632a5;color:white;font-size:15px" onclick="(function(){{
        const u=new parent.SpeechSynthesisUtterance({safe});
        u.rate=.96;if({safe_lang}!=='auto')u.lang={safe_lang};
        parent.speechSynthesis.cancel();parent.speechSynthesis.speak(u);}})()">🔊 Speak</button>
        """, height=48)
    with b:
        st.button("📋 Copy", key=f"{key}_copy", use_container_width=True,
                  on_click=lambda t=str(answer): st.session_state.update(
                      {"_copy_text": t}))
        if st.session_state.get("_copy_text") == str(answer):
            st.code(str(answer), language=None)
            st.caption("Select and copy the text above if automatic clipboard is unavailable.")
    with c:
        if st.button("👍 Like", key=f"{key}_like", use_container_width=True):
            st.session_state.feedback_log.append({"item": key, "rating": "like"})
            st.toast("Thanks for your feedback!")
    with d:
        if st.button("👎 Dislike", key=f"{key}_dislike", use_container_width=True):
            st.session_state.feedback_log.append({"item": key, "rating": "dislike"})
            st.toast("Feedback noted.")

# ---------------- NAVIGATION ----------------
features = [
    "💬 AI Chat", "📄 PDF Assistant", "✍️ Writing Studio", "📝 My Notes",
    "🧮 Calculator", "🎙️ NOVA Voice", "🔎 AI Web Search", "🌐 Translator",
    "📚 AI Study Mode", "🌍 Website Reader", "💻 Coding Lab", "🎨 AI Image Generator"
]
st.sidebar.markdown("## 🦋 NOVA MENU")
feature = st.sidebar.radio("Explore your tools", features)
st.sidebar.divider()
st.sidebar.caption(f"AI feedback: {len(st.session_state.feedback_log)} reactions")
st.sidebar.caption("NOVA AI • Your creative AI workspace")

def show_answer(key):
    answer = st.session_state.answers.get(key)
    if answer:
        st.markdown(answer)
        answer_controls(answer, key)

# ---------------- 1 CHAT ----------------
if feature == "💬 AI Chat":
    st.subheader("💬 AI Chat")
    st.caption("Ask questions, brainstorm, learn, or create.")
    for i, item in enumerate(st.session_state.chat_history):
        with st.chat_message("user"):
            st.write(item["q"])
        with st.chat_message("assistant"):
            st.markdown(item["a"])
            answer_controls(item["a"], f"chat_{i}")
    prompt = st.chat_input("Message NOVA...")
    if prompt:
        with st.spinner("NOVA is thinking..."):
            answer = ask_nova(prompt)
        if answer:
            st.session_state.chat_history.append({"q": prompt, "a": answer})
            st.rerun()

# ---------------- 2 PDF ----------------
elif feature == "📄 PDF Assistant":
    st.subheader("📄 PDF Assistant")
    pdf = st.file_uploader("Upload a PDF", type=["pdf"])
    question = st.text_input("What would you like to know?")
    if st.button("Ask about PDF", type="primary") and pdf and question:
        try:
            import fitz
            doc = fitz.open(stream=pdf.getvalue(), filetype="pdf")
            extracted = "\n".join(page.get_text() for page in doc)
            if not extracted.strip():
                st.warning("No selectable text found in this PDF (it may be scanned).")
            else:
                with st.spinner("Reading your PDF..."):
                    ans = ask_nova("Use this PDF content to answer the question.\n"
                                   + extracted[:90000] + "\nQuestion: " + question)
                if ans: st.session_state.answers["pdf"] = ans
        except Exception as e: st.error(f"PDF error: {e}")
    show_answer("pdf")

# ---------------- 3 WRITING ----------------
elif feature == "✍️ Writing Studio":
    st.subheader("✍️ Writing Studio")
    kind = st.selectbox("Content type", ["Email", "Essay", "Story", "Social post", "Letter", "Resume", "Other"])
    tone = st.selectbox("Tone", ["Friendly", "Professional", "Formal", "Creative", "Simple", "Persuasive"])
    prompt = st.text_area("What should NOVA write?", height=130)
    if st.button("Create", type="primary") and prompt.strip():
        with st.spinner("Writing..."):
            ans = ask_nova(f"Write a {kind} in a {tone} tone. Follow the user's request:\n{prompt}")
        if ans: st.session_state.answers["writing"] = ans
    show_answer("writing")

# ---------------- 4 NOTES ----------------
elif feature == "📝 My Notes":
    st.subheader("📝 My Notes")
    note = st.text_area("Write a note", height=120)
    if st.button("Save note") and note.strip():
        st.session_state.nova_notes.append(note.strip())
        st.success("Note saved for this session.")
    for i, note_text in enumerate(st.session_state.nova_notes):
        with st.expander(f"Note {i+1}"):
            st.write(note_text)
            answer_controls(note_text, f"note_{i}")

# ---------------- 5 CALCULATOR ----------------
elif feature == "🧮 Calculator":
    st.subheader("🧮 Calculator")
    expression = st.text_input("Arithmetic expression", placeholder="(25 + 5) * 3")
    def safe_calculate(expr):
        ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
               ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
               ast.Mod: operator.mod, ast.Pow: operator.pow,
               ast.USub: operator.neg, ast.UAdd: operator.pos}
        def visit(node):
            if isinstance(node, ast.Expression): return visit(node.body)
            if isinstance(node, ast.Constant) and type(node.value) in (int, float):
                if abs(node.value) > 10**12: raise ValueError("Number too large")
                return node.value
            if isinstance(node, ast.UnaryOp) and type(node.op) in ops:
                return ops[type(node.op)](visit(node.operand))
            if isinstance(node, ast.BinOp) and type(node.op) in ops:
                left, right = visit(node.left), visit(node.right)
                if isinstance(node.op, ast.Pow) and abs(right) > 10:
                    raise ValueError("Exponent is too large")
                result = ops[type(node.op)](left, right)
                if isinstance(result, (int, float)) and (not math.isfinite(result) or abs(result) > 1e100):
                    raise ValueError("Result is too large")
                return result
            raise ValueError("Only basic arithmetic is allowed.")
        return visit(ast.parse(expr, mode="eval"))
    if st.button("Calculate", type="primary"):
        try:
            st.session_state.answers["calc"] = f"{expression} = {safe_calculate(expression)}"
        except Exception as e: st.error(f"Calculation error: {e}")
    show_answer("calc")

# ---------------- 6 NOVA VOICE ----------------
elif feature == "🎙️ NOVA Voice":
    st.subheader("🎙️ NOVA Voice")
    st.markdown("Talk naturally with NOVA using the existing Render WebSocket backend.")
    voice_url = get_secret("NOVA_VOICE_WS_URL", "wss://nova-ai-live-voice.onrender.com/ws")
    voice_token = get_secret("NOVA_VOICE_ACCESS_TOKEN", "")
    if not voice_token:
        st.warning("Add NOVA_VOICE_ACCESS_TOKEN to Streamlit Secrets. Do not paste it into public code.")
    else:
        ws_url = voice_url + ("&" if "?" in voice_url else "?") + "token=" + voice_token
        safe_ws = json.dumps(ws_url)
        components.html(f"""
        <div style="background:#11152f;color:#fff;padding:18px;border-radius:18px;border:1px solid #6c55a8;font-family:Arial">
          <div style="font-size:20px;font-weight:bold;margin-bottom:8px">NOVA Live Conversation</div>
          <div id="nova-status" style="color:#9ddcff;margin-bottom:14px">Ready to connect</div>
          <button id="nova-start" style="padding:12px 18px;border:0;border-radius:12px;background:#673ab7;color:white;font-weight:bold">🎙️ Start talking</button>
          <button id="nova-stop" style="padding:12px 18px;border:0;border-radius:12px;background:#a83255;color:white;font-weight:bold;margin-left:8px">■ Stop</button>
          <div id="nova-transcript" style="white-space:pre-wrap;margin-top:14px;color:#e8e5ff"></div>
        </div>
        <script>
        (()=>{{
          const url={safe_ws}, status=document.getElementById('nova-status');
          const transcript=document.getElementById('nova-transcript');
          const start=document.getElementById('nova-start'), stop=document.getElementById('nova-stop');
          let socket=null, stream=null, ctx=null, processor=null, nextPlay=0;
          function setStatus(t){{status.textContent=t;}}
          function pcm16Base64(float32){{
            const buf=new ArrayBuffer(float32.length*2), view=new DataView(buf);
            for(let i=0;i<float32.length;i++){{let s=Math.max(-1,Math.min(1,float32[i]));view.setInt16(i*2,s<0?s*32768:s*32767,true);}}
            let bytes=new Uint8Array(buf), binary=''; for(let i=0;i<bytes.length;i++)binary+=String.fromCharCode(bytes[i]);
            return btoa(binary);
          }}
          async function startLive(){{
            try{{
              stream=await navigator.mediaDevices.getUserMedia({{audio:{{channelCount:1,echoCancellation:true,noiseSuppression:true}}}});
              ctx=new (window.AudioContext||window.webkitAudioContext)({{sampleRate:16000}});
              socket=new WebSocket(url);
              socket.onopen=()=>setStatus('Connected — speak now');
              socket.onmessage=async ev=>{{
                let msg=JSON.parse(ev.data);
                if(msg.type==='connected')setStatus('Connected — speak now');
                if(msg.type==='text')transcript.textContent += msg.data;
                if(msg.type==='error')setStatus('Voice error: '+msg.message);
                if(msg.type==='audio'){{
                  const raw=atob(msg.data), bytes=new Uint8Array(raw.length);
                  for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);
                  const pcm=new Int16Array(bytes.buffer), f=new Float32Array(pcm.length);
                  for(let i=0;i<pcm.length;i++)f[i]=pcm[i]/32768;
                  const buffer=ctx.createBuffer(1,f.length,24000);buffer.copyToChannel(f,0);
                  const src=ctx.createBufferSource();src.buffer=buffer;src.connect(ctx.destination);
                  nextPlay=Math.max(nextPlay,ctx.currentTime);src.start(nextPlay);nextPlay+=buffer.duration;
                }}
                if(msg.type==='interrupted'){{nextPlay=ctx.currentTime;}}
              }};
              socket.onerror=()=>setStatus('WebSocket connection failed. Check Render service and token.');
              socket.onclose=()=>setStatus('Disconnected');
              const source=ctx.createMediaStreamSource(stream);
              processor=ctx.createScriptProcessor(4096,1,1);
              processor.onaudioprocess=e=>{{
                if(!socket||socket.readyState!==1)return;
                const input=e.inputBuffer.getChannelData(0);
                socket.send(JSON.stringify({{type:'audio',data:pcm16Base64(input)}}));
              }};
              source.connect(processor);processor.connect(ctx.destination);
            }}catch(e){{setStatus('Microphone error: '+e.message);}}
          }}
          function stopLive(){{
            try{{if(processor)processor.disconnect();if(stream)stream.getTracks().forEach(t=>t.stop());
            if(socket&&socket.readyState===1)socket.send(JSON.stringify({{type:'stop'}}));
            if(socket)socket.close();if(ctx)ctx.close();}}catch(e){{}}
            socket=null;stream=null;ctx=null;processor=null;setStatus('Stopped');
          }}
          start.addEventListener('click',startLive);stop.addEventListener('click',stopLive);
          window.addEventListener('beforeunload',stopLive);
        }})();
        </script>
        """, height=240)
    st.caption("Live voice requires microphone permission, a deployed Render WebSocket backend, and matching Streamlit Secrets. This browser component is a frontend bridge; it has not been verified against your live Render deployment.")

# ---------------- 7 WEB SEARCH ----------------
elif feature == "🔎 AI Web Search":
    st.subheader("🔎 AI Web Search")
    query = st.text_input("Search the web")
    if st.button("Search and summarize", type="primary") and query.strip():
        if not tavily_key:
            st.warning("Add TAVILY_API_KEY in Streamlit Secrets.")
        else:
            try:
                r = requests.post("https://api.tavily.com/search",
                    json={"api_key": tavily_key, "query": query, "search_depth": "basic"},
                    timeout=25)
                r.raise_for_status()
                results = r.json().get("results", [])
                source_text = "\n\n".join(
                    f"{x.get('title','')}\n{x.get('url','')}\n{x.get('content','')}"
                    for x in results)
                with st.spinner("Summarizing search results..."):
                    ans = ask_nova("Summarize these web search results. Include useful source URLs:\n" + source_text)
                if ans:
                    st.session_state.answers["search"] = ans
                    st.session_state.search_results = results
            except Exception as e: st.error(f"Search error: {e}")
    show_answer("search")
    for item in st.session_state.search_results:
        title = item.get("title", "Source")
        url = item.get("url", "")
        if url: st.markdown(f"- [{title}]({url})")

# ---------------- 8 TRANSLATOR ----------------
elif feature == "🌐 Translator":
    st.subheader("🌐 Translator")
    target = st.selectbox("Translate into", ["Hindi","English","Urdu","Punjabi","Bengali","Tamil","Telugu","Marathi","Gujarati","Kannada","Malayalam","Spanish","French","German","Arabic","Chinese","Japanese","Korean","Portuguese","Russian","Italian","Turkish","Nepali"])
    source = st.text_area("Text to translate", height=150)
    if st.button("Translate", type="primary") and source.strip():
        with st.spinner("Translating..."):
            ans = ask_nova(f"Translate the following text into {target}. Return only the translation:\n{source}")
        if ans: st.session_state.answers["translate"] = ans
    show_answer("translate")

# ---------------- 9 STUDY MODE ----------------
elif feature == "📚 AI Study Mode":
    st.subheader("📚 AI Study Mode")
    topic = st.text_area("Topic or question", height=120)
    level = st.selectbox("Learning level", ["Beginner","School","High school","College","Advanced"])
    action = st.selectbox("Study activity", ["Explain simply","Quiz me","Make flashcards","Summarize","Create a study plan"])
    if st.button("Start studying", type="primary") and topic.strip():
        with st.spinner("Preparing your study material..."):
            ans = ask_nova(f"{action}: {topic}. Target level: {level}. Be clear and structured.")
        if ans: st.session_state.answers["study"] = ans
    show_answer("study")

# ---------------- 10 WEBSITE READER ----------------
elif feature == "🌍 Website Reader":
    st.subheader("🌍 Website Reader")
    url = st.text_input("Website URL", placeholder="https://example.com")
    if st.button("Read website", type="primary") and url.strip():
        try:
            from bs4 import BeautifulSoup
            if not url.startswith(("https://","http://")):
                raise ValueError("URL must begin with http:// or https://")
            response = requests.get(url, headers={"User-Agent":"Mozilla/5.0 NOVAReader"}, timeout=20)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            for tag in soup(["script","style","noscript","svg"]): tag.decompose()
            page_text = soup.get_text(" ", strip=True)[:45000]
            with st.spinner("Reading page..."):
                ans = ask_nova("Summarize this webpage accurately and mention key points:\n" + page_text)
            if ans: st.session_state.answers["website"] = ans
        except Exception as e: st.error(f"Website reader error: {e}")
    show_answer("website")

# ---------------- 11 CODING LAB ----------------
elif feature == "💻 Coding Lab":
    st.subheader("💻 Coding Lab")
    language = st.selectbox("Programming language", ["Python","JavaScript","HTML/CSS","Java","C++","SQL"])
    mode = st.selectbox("Task", ["Write code","Debug code","Explain code","Optimize code"])
    task = st.text_area("Describe the task or paste code", height=180)
    if st.button("Run Coding Lab", type="primary") and task.strip():
        with st.spinner("Working on your code..."):
            ans = ask_nova(f"{mode} in {language}. Explain assumptions and provide a complete solution:\n{task}")
        if ans: st.session_state.answers["coding"] = ans
    show_answer("coding")

# ---------------- 12 IMAGE GENERATOR ----------------
elif feature == "🎨 AI Image Generator":
    st.subheader("🎨 AI Image Generator")
    prompt = st.text_area("Describe the image you want", height=120)
    style = st.selectbox("Style", ["Photorealistic","Anime","Digital art","3D render","Watercolor","Fantasy","Cinematic","Logo"])
    ratio = st.selectbox("Aspect ratio", ["1:1","16:9","9:16","4:3","3:4"])
    if st.button("Generate image", type="primary"):
        if not prompt.strip():
            st.warning("Describe your image first.")
        elif not gc:
            st.error("Image generation requires a Gemini API key.")
        else:
            try:
                with st.spinner("Creating your image..."):
                    result = gc.models.generate_content(
                        model="gemini-2.5-flash-image",
                        contents=f"Create an image. Style: {style}. Aspect ratio: {ratio}. Prompt: {prompt}"
                    )
                image_bytes = None
                for part in (getattr(result, "parts", None) or []):
                    if getattr(part, "inline_data", None):
                        image_obj = part.as_image()
                        buffer = io.BytesIO()
                        image_obj.save(buffer, format="PNG")
                        image_bytes = buffer.getvalue()
                        break
                if image_bytes:
                    st.session_state.generated_image_bytes = image_bytes
                else:
                    st.error("The model did not return image data.")
            except Exception as e: st.error(f"Image generation error: {e}")
    if st.session_state.generated_image_bytes:
        st.image(st.session_state.generated_image_bytes, caption="Created by NOVA", use_container_width=True)
        st.download_button("Download image", st.session_state.generated_image_bytes,
                           file_name="nova_image.png", mime="image/png")

st.markdown("---")
st.markdown('<div class="small-muted">NOVA AI • Built for learning, creativity and exploration</div>', unsafe_allow_html=True)
