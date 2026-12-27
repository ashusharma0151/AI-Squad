"""Use a running local Ollama server or start a private one for this session."""

import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time


class LocalModel:
    def __init__(self, model="qwen2.5:3b", report=print):
        self.model = model
        self.port = 11434
        self.process = None
        self.temp = None
        self.ready = False
        self.report = report

    def _request(self, endpoint, data=None, timeout=3):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            body = json.dumps(data).encode() if data is not None else None
            conn.request("POST" if body else "GET", endpoint, body,
                         {"Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status != 200:
                raise OSError(f"Ollama HTTP {response.status}")
            return json.loads(response.read())
        finally:
            conn.close()

    def _start(self):
        executable = shutil.which("ollama")
        if not executable:
            raise OSError("Install Ollama from https://ollama.com/download first.")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.report("Starting local Ollama. The first reply can take a minute.")
        # Keep the model files where they are. Isolate the temporary server's state.
        self.temp = tempfile.TemporaryDirectory(prefix="squad-", ignore_cleanup_errors=True)
        env = {k: v for k, v in os.environ.items()
               if k.upper() not in {"GEMINI_API_KEY", "GOOGLE_API_KEY", "GROQ_API_KEY"}}
        env.update(OLLAMA_HOST=f"127.0.0.1:{self.port}", OLLAMA_NO_CLOUD="1",
                   OLLAMA_MODELS=os.getenv("OLLAMA_MODELS") or str(Path.home()/".ollama"/"models"),
                   OLLAMA_NOPRUNE="1", OLLAMA_NUM_PARALLEL="1",
                   HOME=self.temp.name, USERPROFILE=self.temp.name)
        if os.getenv("SQUAD_GPU", "0") != "1":
            env.update(CUDA_VISIBLE_DEVICES="-1", ROCR_VISIBLE_DEVICES="-1",
                       GGML_VK_VISIBLE_DEVICES="-1")
        self.process = subprocess.Popen(
            [executable, "serve"], env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        deadline = time.monotonic() + 75
        while self.process.poll() is None and time.monotonic() < deadline:
            try:
                return self._request("/api/tags")
            except (OSError, http.client.HTTPException):
                time.sleep(0.35)
        raise OSError("Ollama could not start. Run ollama serve and try again.")

    def connect(self):
        if self.ready:
            return
        try:
            tags = self._request("/api/tags")
        except (OSError, http.client.HTTPException):
            self.close()
            tags = self._start()
        model = next((m for m in tags["models"] if m.get("name") == self.model), None)
        if not model or model.get("remote_host") or self.model.endswith("-cloud"):
            raise OSError(f"Local model missing. Run ollama pull {self.model} first.")
        self.ready = True

    def chat(self, system, prompt, schema=None):
        options = {"num_ctx": 4096, "num_thread": 4, "num_predict": 220, "temperature": 0.55}
        if os.getenv("SQUAD_GPU", "0") != "1":
            options["num_gpu"] = 0
        try:
            self.connect()
            response = self._request("/api/chat", {
                "model": self.model, "stream": False, "keep_alive": "3m",
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": prompt}],
                "options": options,
                **({"format":schema} if schema else {}),
            }, timeout=180)
            return response["message"]["content"]
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
            self.ready = False
            raise

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
            self.process = None
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None
        self.ready = False
        self.port = 11434
