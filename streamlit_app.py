"""AI Squad local Streamlit chatbot."""
import streamlit as st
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
    except Exception: enabled=set()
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

st.markdown('<div class="hero"><h1>AI Squad</h1><p>Chat with your AI team, compare answers, and debate difficult questions in one place.</p></div>',unsafe_allow_html=True)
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
