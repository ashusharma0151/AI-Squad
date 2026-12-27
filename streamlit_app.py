"""AI Squad local Streamlit chatbot."""
import streamlit as st
import streamlit.components.v1 as components
import providers, vault

st.set_page_config(page_title="AI Squad", page_icon="🤖", layout="wide")
st.markdown("""<style>
.stApp{background:radial-gradient(circle at 15% 0%,#f1d9e4 0,#b8b0d7 28%,#17243e 58%,#080b11 100%)}
[data-testid=stSidebar]{background:linear-gradient(180deg,#0b1320,#080c13);border-right:1px solid #304866}
.hero{position:relative;overflow:hidden;padding:38px 42px;border:1px solid #ffffff99;border-radius:26px;background:linear-gradient(135deg,#f2d4e2dd,#a88fdacc 48%,#5d56a9cc);box-shadow:inset 0 1px #fff9,0 5px 0 #443879,0 25px 60px #190f3f99;transform:translateY(-2px)}
.hero:before,.hero:after{content:"";position:absolute;border-radius:50%;filter:blur(.2px);background:radial-gradient(circle at 30% 25%,#fff9,#c9c1ff99 28%,#6751c455 65%,#fff0 70%);box-shadow:inset -16px -18px 30px #452a8a66,0 14px 26px #2b176855;pointer-events:none;animation:floatOrb 6s ease-in-out infinite}
.hero:before{width:92px;height:92px;right:16%;top:18px}.hero:after{width:46px;height:46px;right:8%;bottom:20px;animation-delay:-2s}
.hero h1{margin:0;color:#fff;text-shadow:0 3px 5px #3d246c99;font-size:2.4rem;position:relative;z-index:1}.hero p{color:#fff;position:relative;z-index:1}
@keyframes floatOrb{0%,100%{transform:translateY(0) rotate(0)}50%{transform:translateY(-12px) rotate(8deg)}}
.metric{background:linear-gradient(145deg,#2b4664 0%,#1b2b42 48%,#142033 100%);border:1px solid #4a6c8d;border-radius:16px;padding:17px;box-shadow:inset 0 1px #ffffff20,0 3px 0 #09111c,0 12px 24px #0007;transition:transform .18s ease,box-shadow .18s ease}
.metric:hover{transform:translateY(-5px);box-shadow:inset 0 1px #ffffff2b,0 5px 0 #09111c,0 22px 34px #0009}
.metric small{color:#a9bdd5;text-transform:uppercase;letter-spacing:.08em}.metric strong{display:block;color:#74e3c2;font-size:1.45rem;margin-top:6px;text-shadow:0 2px 8px #74e3c244}
</style>""", unsafe_allow_html=True)

@st.cache_resource
def load_router():
    router=providers.Router(report=lambda _:None)
    try: keys, enabled=vault.read(); router.keys.update(keys)
    except Exception:
        # Streamlit Cloud supplies secrets as environment variables; never
        # persist or render them in the UI.
        enabled={name for name, key in router.keys.items() if key}
    return router,enabled

router, enabled=load_router()
if "messages" not in st.session_state: st.session_state.messages=[]
with st.sidebar:
    st.markdown("## 🤖 AI Squad")
    st.caption("Your local multi-model AI workspace")
    options=["Qwen"]+sorted(enabled & {"Gemini","Groq","NVIDIA"})
    target=st.selectbox("Active model",options)
    debate=st.toggle("Debate mode")
    rounds=st.slider("Rebuttal rounds",1,3,1,disabled=not debate)
    st.divider(); st.markdown("### Model status")
    for name in options:
        st.write(f"🟢 **{name}** · {providers.model_status(router,name)}")
    if st.button("New conversation",use_container_width=True): st.session_state.messages=[]; st.rerun()

components.html("""
<style>
*{box-sizing:border-box}body{margin:0;background:transparent;font-family:Arial,sans-serif;overflow:hidden}
.scene{height:330px;position:relative;overflow:hidden;border-radius:26px;border:1px solid #ffffff99;background:linear-gradient(#f3dce7 0%,#d4b0da 20%,#6d67bd 43%,#1d3470 70%,#07132c 100%);box-shadow:inset 0 1px #fff9,0 6px 0 #252b70,0 25px 60px #190f3f99;transition:transform .12s ease}
.scene:after{content:"";position:absolute;inset:0;background:linear-gradient(115deg,#ffffff38,transparent 42%),repeating-linear-gradient(170deg,#b6dfff1c 0 2px,transparent 2px 25px);pointer-events:none}
.title{position:absolute;z-index:3;left:32px;top:36px;color:white;text-shadow:0 3px 5px #3d246c99}.title h1{font-size:42px;margin:0 0 8px}.title p{font-size:17px;margin:0}
.orb{position:absolute;border-radius:50%;background:radial-gradient(circle at 30% 25%,#fff,#d7d0ff 25%,#8068cf 58%,#321c7566 72%,transparent 73%);box-shadow:inset -15px -18px 28px #43238b77,0 15px 28px #28145d66;animation:float 6s ease-in-out infinite}.one{width:85px;height:85px;right:18%;top:28px}.two{width:42px;height:42px;right:8%;bottom:28px;animation-delay:-2s}.three{width:28px;height:28px;left:62%;bottom:35px;animation-delay:-4s}@keyframes float{50%{transform:translateY(-13px) rotate(12deg)}}
.diver{position:absolute;z-index:2;right:34%;top:125px;width:76px;height:115px;transition:transform .15s ease;filter:drop-shadow(0 12px 12px #050b2866)}.diver .head{position:absolute;left:19px;top:0;width:42px;height:42px;border-radius:50%;background:#ffd4bd;box-shadow:inset -7px -5px #e79c91}.diver .hair{position:absolute;left:13px;top:-5px;width:50px;height:28px;border-radius:60% 60% 30% 30%;background:#271c4e;transform:rotate(-8deg)}.diver .eye{position:absolute;top:20px;width:6px;height:8px;border-radius:50%;background:#39205c}.diver .eye.left{left:27px}.diver .eye.right{left:46px}.diver .body{position:absolute;left:19px;top:38px;width:44px;height:51px;border-radius:18px 18px 12px 12px;background:linear-gradient(145deg,#ff76b7,#7259d1);box-shadow:inset -8px -5px #3d2c91}.diver .arm{position:absolute;top:48px;width:13px;height:43px;border-radius:10px;background:#ffd4bd}.diver .arm.left{left:9px;transform:rotate(30deg)}.diver .arm.right{right:7px;transform:rotate(-32deg)}.diver .leg{position:absolute;top:83px;width:14px;height:32px;border-radius:10px;background:#5144a9}.diver .leg.left{left:25px;transform:rotate(12deg)}.diver .leg.right{left:45px;transform:rotate(-12deg)}
.pill{position:absolute;right:28px;bottom:24px;padding:13px 18px;border-radius:18px;color:white;background:linear-gradient(135deg,#47329e,#8e54da);box-shadow:0 6px 0 #3a267d,0 12px 24px #32136d66;font-size:15px}
</style><div class="scene" id="scene"><div class="title"><h1>AI Squad</h1><p>Chat with your AI team, compare answers, and debate difficult questions.</p></div><div class="orb one"></div><div class="orb two"></div><div class="orb three"></div><div class="diver"><i class="hair"></i><i class="head"><i class="eye left"></i><i class="eye right"></i></i><i class="body"></i><i class="arm left"></i><i class="arm right"></i><i class="leg left"></i><i class="leg right"></i></div><div class="pill">Move your cursor ✦</div></div>
<script>
const s=document.getElementById('scene');let last=0;
function tilt(x,y){const r=s.getBoundingClientRect(),dx=(x-r.left-r.width/2)/r.width,dy=(y-r.top-r.height/2)/r.height;const now=performance.now();if(now-last<28)return;last=now;s.style.transform=`perspective(900px) rotateX(${-dy*4}deg) rotateY(${dx*5}deg) translate(${dx*3}px,${dy*3}px)`;document.querySelector('.diver').style.transform=`translate(${dx*30}px,${dy*22}px) rotate(${-dy*8}deg)`;}
s.addEventListener('pointermove',e=>tilt(e.clientX,e.clientY));s.addEventListener('pointerleave',()=>s.style.transform='');
window.addEventListener('deviceorientation',e=>{if(e.gamma!=null)tilt(innerWidth/2+e.gamma*8,innerHeight/2+e.beta*3)});
</script>
""",height=260,scrolling=False)
cols=st.columns(4)
for col,title,value in zip(cols,("Active model","Messages","Memory","Mode"),(target,len(st.session_state.messages),"Ready","Debate" if debate else "Chat")):
    col.markdown(f'<div class="metric"><small>{title}</small><strong>{value}</strong></div>',unsafe_allow_html=True)
st.markdown("### Conversation")
for message in st.session_state.messages:
    with st.chat_message(message["role"]): st.markdown(message["content"])

prompt=st.chat_input("Ask AI Squad anything...")
if prompt:
    st.session_state.messages.append({"role":"user","content":prompt})
    with st.chat_message("user"): st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("AI Squad is thinking…"):
            system="You are a helpful member of AI Squad. Answer clearly and directly."
            try:
                if target=="Qwen": answer=router.local.chat(system,prompt)
                elif target=="Gemini": answer=providers.gemini(router.models[target][0],router.keys[target],system,prompt)
                elif target=="Groq": answer=providers.groq(router.models[target][0],router.keys[target],system,prompt)
                else: answer=providers.openai_cloud("integrate.api.nvidia.com",router.models[target][0],router.keys[target],system,prompt)
                if debate:
                    peers=[n for n in options if n!=target]; parts=[f"**{target}**\n{answer}"]
                    for name in peers:
                        try:
                            if name=="Qwen": text=router.local.chat(system,prompt)
                            elif name=="Gemini": text=providers.gemini(router.models[name][0],router.keys[name],system,prompt)
                            elif name=="Groq": text=providers.groq(router.models[name][0],router.keys[name],system,prompt)
                            else: text=providers.openai_cloud("integrate.api.nvidia.com",router.models[name][0],router.keys[name],system,prompt)
                            parts.append(f"**{name}**\n{text}")
                        except Exception as exc: parts.append(f"**{name}** unavailable: {exc}")
                    answer="\n\n---\n\n".join(parts)
                st.markdown(answer); st.session_state.messages.append({"role":"assistant","content":answer})
            except Exception as exc:
                answer=f"I couldn't complete that request: {exc}"; st.error(answer); st.session_state.messages.append({"role":"assistant","content":answer})
