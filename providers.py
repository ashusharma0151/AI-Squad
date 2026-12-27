"""Gemini and Groq over HTTPS, with local Ollama as the final fallback."""

from collections.abc import Callable
from dataclasses import dataclass, field
import http.client
import json
import os
import re
import time

from local_model import LocalModel


class Unavailable(Exception):
    """No valid reply this turn. The caller should keep the debate on disk."""


class Blocked(Exception):
    """Stop instead of rerouting content rejected for safety reasons."""


class ProviderError(Exception):
    def __init__(self, status, retry=0):
        super().__init__(f"HTTP {status}")
        self.status, self.retry = status, retry


def post(host, path, headers, body):
    conn = http.client.HTTPSConnection(host, timeout=30)
    try:
        conn.request("POST", path, json.dumps(body).encode(),
                     {"Content-Type": "application/json", **headers})
        response = conn.getresponse()
        if response.status != 200:
            retry = response.getheader("Retry-After", "")
            raise ProviderError(response.status, int(retry) if retry.isdecimal() else 0)
        return json.loads(response.read())
    finally:
        conn.close()

def omni_post(path, body):
    conn = http.client.HTTPConnection(os.getenv("OMNIROUTE_HOST", "127.0.0.1:20128"), timeout=30)
    try:
        conn.request("POST", "/v1" + path, json.dumps(body).encode(), {"Content-Type":"application/json"})
        response=conn.getresponse()
        if response.status != 200: raise ProviderError(response.status)
        return json.loads(response.read())
    finally: conn.close()

def omni(model, system, prompt):
    data=omni_post("/chat/completions", {"model": model, "messages":[{"role":"system","content":system},{"role":"user","content":prompt}], "max_tokens":1024})
    return data["choices"][0]["message"]["content"]


def gemini(model, key, system, prompt):
    data = post("generativelanguage.googleapis.com", f"/v1beta/models/{model}:generateContent",
                {"x-goog-api-key": key},
                {"systemInstruction": {"parts": [{"text": system}]},
                 "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                 "generationConfig": {"maxOutputTokens": 1024}})
    if data.get("promptFeedback", {}).get("blockReason"):
        raise Blocked("Gemini declined this prompt.")
    answer = data["candidates"][0]
    if answer.get("finishReason") in {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"}:
        raise Blocked("Gemini declined this reply.")
    return "\n".join(p["text"] for p in answer["content"]["parts"]
                     if "text" in p and not p.get("thought"))


def groq(model, key, system, prompt):
    body = {"model": model, "max_completion_tokens": 512,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": prompt}]}
    if model == "qwen/qwen3.8-27b":
        body["reasoning_effort"] = "none"
    data = post("api.groq.com", "/openai/v1/chat/completions",
                {"Authorization": "Bearer " + key}, body)
    answer = data["choices"][0]
    if answer.get("finish_reason") == "content_filter":
        raise Blocked("Groq declined this reply.")
    return answer["message"]["content"]

def openai_cloud(host, model, key, system, prompt):
    data=post(host, "/v1/chat/completions", {"Authorization":"Bearer "+key},
              {"model":model,"max_tokens":1024,"messages":[{"role":"system","content":system},{"role":"user","content":prompt}]})
    return data["choices"][0]["message"]["content"]


def model_names(variable, default):
    ids = [s.strip() for s in os.getenv(variable, default).split(",")]
    return list(dict.fromkeys(s for s in ids if re.fullmatch(r"[a-zA-Z0-9._/-]+", s)))


@dataclass
class Router:
    report: Callable[[str], None] = print
    cloud: bool = False
    keys: dict = field(default_factory=lambda: {
        "Gemini": os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY", ""),
        "Groq": os.getenv("GROQ_API_KEY", ""),
        "NVIDIA": os.getenv("NVIDIA_API_KEY", "")}, repr=False)

    def __post_init__(self):
        self.models = {
            "Gemini": model_names("GEMINI_MODELS", "gemini-3.5-flash-lite,gemini-3.1-flash-lite"),
            "Groq": model_names("GROQ_MODELS", "qwen/qwen3.8-27b"),
            "NVIDIA": model_names("NVIDIA_MODELS", "nvidia/nemotron-3.5-lightning-30b-a3b"),
        }
        self.local = LocalModel(report=self.report)
        self.cooldowns = {}

    def candidates(self, preferred):
        if self.cloud:
            for name in (preferred, "Groq" if preferred == "Gemini" else "Gemini", "NVIDIA"):
                if self.keys.get(name):
                    for model in self.models[name]:
                        if self.cooldowns.get((name, model), 0) <= time.monotonic():
                            yield name, model
        yield "Ollama", self.local.model

    def answer(self, preferred, system, prompt):
        for name, model in self.candidates(preferred):
            try:
                if name == "Ollama":
                    text = self.local.chat(system, prompt)
                else:
                    if name == "Gemini": text = gemini(model, self.keys[name], system, prompt)
                    elif name == "Groq": text = groq(model, self.keys[name], system, prompt)
                    elif name == "NVIDIA": text = openai_cloud("integrate.api.nvidia.com", model, self.keys[name], system, prompt)
                    else: text = omni(model, system, prompt)
                if not isinstance(text, str) or not text.strip():
                    raise ValueError("Empty reply")
                return {"provider": name, "model": model, "text": text.strip()}
            except ProviderError as error:
                if error.status in (401, 403):
                    for other in self.models[name]:
                        self.cooldowns[name, other] = float("inf")
                    reason = "key or access rejected"
                else:
                    pause = 3600 if error.status in (400, 404, 410) else max(60, error.retry)
                    self.cooldowns[name, model] = time.monotonic() + pause
                    reason = str(error)
            except (OSError, http.client.HTTPException, ValueError, KeyError,
                    TypeError, AttributeError, IndexError) as error:
                if name == "Ollama":
                    info = str(error) if isinstance(error, OSError) else "Unexpected response."
                    raise Unavailable(f"Local Ollama unavailable. {info}") from None
                self.cooldowns[name, model] = time.monotonic() + 60
                reason = "connection problem or empty response"
            self.report(f"{name} ({model}) skipped ({reason}). Trying the next model.")

class Kaggle14B:
    """Session-only Jupyter client for the user's existing GPU Lab kernel."""
    model="Qwen2.5-14B-Instruct"
    def __init__(self,url):
        from urllib.parse import urlsplit,parse_qs,unquote
        raw=url.strip().strip('"<>').strip()
        if not raw:
            raise ValueError("Copy the VSCode Compatible URL from Kaggle, then click Paste.")
        # Replace duplicate identical links left by repeated keyboard pastes.
        parts=re.split(r'(?=https://)',raw,flags=re.I)
        if len(parts)>2:
            links=[part.strip() for part in parts if part.strip()]
            if len(set(links))!=1:
                raise ValueError("Multiple links detected. Use Paste to replace the field.")
            raw=links[0]
        try:
            u=urlsplit(raw)
        except ValueError:
            raise ValueError("Incomplete URL. Copy the entire VSCode Compatible URL.") from None
        if u.scheme!='https' or not re.fullmatch(r'[a-z0-9-]+\.jupyter-proxy\.kaggle\.net(?::443)?',u.netloc,re.I):
            raise ValueError("Wrong address. In Run → Kaggle Jupyter Server, copy the VSCode Compatible URL.")
        if u.fragment or not raw.isascii() or re.search(r'[\x00-\x20\x7f\\]',raw):
            raise ValueError("The link contains extra characters. Copy it again with Kaggle’s copy button.")
        # Signed tokens can contain punctuation and consecutive dots within one segment.
        path=unquote(u.path)
        if any(x in ('.','..') for x in path.split('/')) or re.search(r'[\x00-\x1f\\]',path):
            raise ValueError("Invalid notebook path. Copy a fresh Kaggle session link.")
        if not u.path.strip('/') and not u.query:
            raise ValueError("Missing session details. Copy the full VSCode Compatible URL.")
        self.host=u.hostname
        self.base=u.path.rstrip('/')
        self.query=u.query
        self.headers={}
        token=parse_qs(u.query).get('token',[''])[0]
        if re.search(r'[\x00-\x20\x7f]',token) or not token.isascii():
            raise ValueError("Invalid session token. Copy a new VS Code link.")
        if token: self.headers['Authorization']='token '+token
        self.kernel=None

    def status(self):
        if not self.kernel: return "Disconnected"
        state=_check(self.host,self.base+"/api/kernels/"+self.kernel+
                     ("?"+self.query if self.query else ""),self.headers)
        if isinstance(state,str): return state
        if state.get("id")!=self.kernel: return "Expired"
        return {"idle":"Connected","busy":"Busy","starting":"Busy"}.get(state.get("execution_state"),"Offline")

    def connect(self):
        import http.client
        c=http.client.HTTPSConnection(self.host,timeout=16)
        try:
            c.request("GET",self.base+"/api/kernels"+("?"+self.query if self.query else ""),headers=self.headers)
            result=c.getresponse()
            if result.status in (401,403,404,410):
                raise PermissionError()
            if result.status!=200: raise OSError()
            kernels=json.loads(result.read(1000000))
        except PermissionError:
            raise OSError("Kaggle rejected this session. Start GPU Lab and copy its current VS Code link.") from None
        except Exception:
            raise OSError("Could not reach the Kaggle server. Check your connection and the active notebook.") from None
        finally:
            c.close()
        for k in kernels:
            if not re.fullmatch(r'[\w-]+',k['id']) or k.get('execution_state')=='busy': continue
            self.kernel=k['id']
            if self._run(None)=="ready": return
        self.kernel=None
        raise OSError("No idle dual-GPU Qwen 14B kernel. Run the GPU Lab model cell first.")

    def _run(self,messages):
        import sys,uuid,time,datetime
        from pathlib import Path
        wheel=str(Path(__file__).with_name("websocket_client-1.9.2-py3-none-any.whl"))
        if wheel not in sys.path: sys.path.insert(0,wheel)
        import websocket
        if not self.kernel: raise OSError("Connect Kaggle first.")
        sid=uuid.uuid4().hex
        mid=uuid.uuid4().hex
        url="wss://"+self.host+self.base+"/api/kernels/"+self.kernel+"/channels?session_id="+sid
        if self.query: url+="&"+self.query
        # User text is serialized as data only, never interpolated as executable source.
        check="""'net' in globals() and 'tok' in globals() and '14b' in str(net.config._name_or_path).lower() and 'qwen' in str(net.config._name_or_path).lower() and {next(layer.parameters()).device.index for layer in net.model.layers}=={0,1}"""
        if messages is None:
            code="print('ready' if "+check+" else 'not loaded')"
        else:
            code="""def _squad_reply(messages):
    import torch
    inputs=tok(tok.apply_chat_template(messages,tokenize=False,add_generation_prompt=True),return_tensors='pt',add_special_tokens=False).to('cuda:0')
    with torch.inference_mode():
        ids=net.generate(**inputs,do_sample=False,max_new_tokens=500)[0,inputs.input_ids.shape[1]:]
    print(tok.decode(ids,skip_special_tokens=True))
try:
    assert """+check+"""
    _squad_reply("""+ascii(messages)+""")
finally:
    del _squad_reply"""
        msg=dict(channel="shell",header=dict(msg_id=mid,session=sid,username="ai-squad",
            msg_type="execute_request",version="5.3",date=datetime.datetime.now(datetime.timezone.utc).isoformat()),
            parent_header={},metadata={},content=dict(code=code,silent=False,store_history=False,
            user_expressions={},allow_stdin=False,stop_on_error=False))
        ws=None
        try:
            ws=websocket.create_connection(url,header=self.headers,timeout=18,redirect_limit=0,
                                          origin="https://"+self.host)
            ws.send(json.dumps(msg))
            until=time.monotonic()+(220 if messages else 25)
            output=[]
            while time.monotonic()<until:
                ws.settimeout(min(75,max(1,until-time.monotonic())))
                packet=ws.recv()
                if not packet: break
                if isinstance(packet,bytes): continue
                event=json.loads(packet)
                if event.get("parent_header",{}).get("msg_id")!=mid: continue
                kind=event["header"]["msg_type"]
                content=event["content"]
                if kind=="error": break
                if kind=="stream" and content.get("name")=="stdout": output.append(content["text"])
                if kind=="status" and content.get("execution_state")=="idle":
                    answer="".join(output).strip()
                    if answer: return answer
                    break
        except Exception:
            pass
        finally:
            if ws:
                try: ws.close()
                except Exception: pass
        raise OSError("Kaggle session unavailable. Check GPU Lab and reconnect.")

    def chat(self,system,prompt,schema=None):
        if schema: system+=" Output only valid JSON, without Markdown. Schema: "+json.dumps(schema)
        answer=self._run([{"role":"system","content":system},{"role":"user","content":prompt}])
        if schema: answer=answer.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return answer

def _check(host,path,headers):
    # Only metadata. No prompts, test generations or notebook execution.
    conn=http.client.HTTPSConnection(host,timeout=6)
    try:
        conn.request("GET",path,headers=headers)
        res=conn.getresponse()
        if res.status==429: return "Rate limit"
        if res.status in (401,403): return "Auth error"
        if res.status==404: return "Expired"
        if res.status!=200: return "Unavailable"
        return json.loads(res.read(2000000))
    finally:
        conn.close()

def model_status(router,name):
    try:
        if name=="Kaggle":
            return router.kaggle.status() if router.kaggle else "Disconnected"
        if name=="Qwen":
            try: tags=router.local._request("/api/tags",timeout=2)
            except OSError: return "Standby"
            return "Ready" if any(m.get("name")==router.local.model and not m.get("remote_host")
                                  for m in tags["models"]) else "Missing"
        key=router.keys.get(name)
        if not key: return "No key"
        if name=="Gemini":
            data=_check("generativelanguage.googleapis.com","/v1beta/models?pageSize=100",{"x-goog-api-key":key})
        elif name=="Groq":
            data=_check("api.groq.com","/openai/v1/models",{"Authorization":"Bearer "+key})
        elif name=="NVIDIA":
            data=_check("integrate.api.nvidia.com","/v1/models",{"Authorization":"Bearer "+key})
        else:
            return "Unavailable"
        if isinstance(data,str): return data
        models=({m["name"].removeprefix("models/") for m in data["models"]} if name=="Gemini"
                else {m["id"] for m in data["data"]})
        return "Available" if models.intersection(router.models[name]) else "Not listed"
    except Exception:
        return "Offline"
