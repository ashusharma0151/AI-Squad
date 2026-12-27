# AI Squad v0.1.0

The first release provides a Windows desktop app for multi-model chat and collaboration.

Included: local Qwen 3B, Gemini, Groq, NVIDIA Nemotron, optional Kaggle Qwen 14B, debate mode, automatic memory, local PDF Q&A, encrypted API-key storage, fallback routing, model health monitoring, and the professional dashboard.

## Build

```powershell
python -m pip install pyinstaller
.\build_release.ps1
```

The executable is created at `dist\AI-Squad.exe`.

## Validation

```powershell
python -B -m unittest -q
```
