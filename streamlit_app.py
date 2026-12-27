"""AI Squad local Streamlit chatbot."""
import streamlit as st
import providers, vault

st.set_page_config(page_title="AI Squad", page_icon="🤖", layout="wide")
st.markdown("""<style>.stApp{background:radial-gradient(circle at 15% 0%,#1b3150,#0d111a 45%)}[data-testid=stSidebar]{background:#0a0f18}.hero{padding:24px 28px;border:1px solid #304866;border-radius:20px;background:linear-gradient(135deg,#1d3049,#172236);box-shadow:0 18px 45px #0005}.hero h1{margin:0;color:#f1f5fb}.hero p{color:#a9b8cc}.metric{background:linear-gradient(145deg,#23344c,#192536);border:1px solid #385271;border-radius:15px;padding:16px}.metric small{color:#9db0c8;text-transform:uppercase}.metric strong{display:block;color:#74e3c2;font-size:1.4rem;margin-top:5px}</style>""", unsafe_allow_html=True)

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
