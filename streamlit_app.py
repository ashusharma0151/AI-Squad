"""AI Squad local Streamlit chatbot."""
import streamlit as st
import providers, vault

st.set_page_config(page_title="AI Squad", page_icon="🤖", layout="wide")
st.markdown("""<style>
.stApp{background:radial-gradient(circle at 15% 0%,#28466b 0,#0d111a 42%,#080b11 100%)}
[data-testid=stSidebar]{background:linear-gradient(180deg,#0b1320,#080c13);border-right:1px solid #304866}
.hero{position:relative;padding:28px 32px;border:1px solid #496887;border-radius:22px;background:linear-gradient(135deg,#294667,#172236);box-shadow:inset 0 1px #ffffff22,0 4px 0 #0a1019,0 20px 48px #0008;transform:translateY(-2px)}
.hero:after{content:"";position:absolute;inset:0;border-radius:22px;background:linear-gradient(120deg,#ffffff12,transparent 40%);pointer-events:none}
.hero h1{margin:0;color:#f1f5fb;text-shadow:0 2px 3px #0008}.hero p{color:#b7c8dd}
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
