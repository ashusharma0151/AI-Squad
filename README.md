# AI Squad

Ask a question and watch the **Builder** propose an answer, the **Challenger** test it, and the **Verdict** settle on a recommendation. Every reply shows which model actually generated it.

## Start on Windows

1. Open the AI Squad shortcut for desktop chat and Debate.
2. For the optional terminal interface, run `python main.py` in the terminal.
3. Try *I have 20 minutes to revise binary search. Should I read the algorithm or solve a problem first?*
4. Ask a follow-up. The next debate includes the previous question and final reply. Use `/new` to change topics.

The default runs locally. The same Qwen 2.5 3B model plays every role. You need Python 3.10 or newer, [Ollama](https://ollama.com/download) and the local model. There are no pip dependencies. If you are on another computer and the model is missing, start Ollama and run `ollama pull qwen2.5:3b` once. That download is about 1.9 GB. AI Squad never downloads a model automatically.

## Commands

| Command | What happens |
| --- | --- |
| `/rounds 0` | Get one direct answer. |
| `/rounds 1` | Get the default three replies. |
| `/rounds 2` | Get a proposal, critique, revision, second critique and verdict. |
| `/spicy` | Turn playful debate on or off. |
| `/history` | List recent saved topics in the current mode. |
| `/resume` | Reopen the latest topic and finish missing replies. |
| `/resume 2` | Reopen the second topic listed by `/history`. |
| `/status` | Show the current mode, model names and which keys are present. |
| `/new` | Start fresh without deleting anything. |
| `/exit` | Close AI Squad. |

### Add Gemini and Groq

Use `/keys` in the interactive terminal. Enter each API key at its hidden prompt. Press Enter to skip one. These entries stay in memory until exit. Never paste keys as chat questions. You can also use the environment variables `GEMINI_API_KEY` and `GROQ_API_KEY`.

Use `/cloud` to enable the configured providers. Gemini takes the Builder and Verdict roles. Groq takes the Challenger role. A failed model can fall back to another configured model, the other provider, or local Qwen. Rate-limited models get a cooldown. A content refusal stops the debate. The Groq client uses Groq's own host. No OpenAI key or OpenAI API call is used.

Cloud mode can send the question and recent discussion to both configured providers. Check your plan and usage limits first. Each turn may make more than one attempt. Use `/local` to return to local-only replies. Switching modes clears the active context. To reopen a saved cloud discussion, enable cloud mode before using `/resume`.

### Storage and troubleshooting

- The program saves plain-text JSON in `sessions/local` and `sessions/cloud` beside the code. It saves the question before the first request and updates the transcript after each successful reply. Keep the folder private.
- If Ollama is unavailable, the app tries to start a temporary server on this computer. It stops its own server on normal exit and leaves an existing server running. If startup fails, run `ollama serve` in a separate terminal, then use `/resume`.
- CPU inference is the default for this laptop. To try Ollama's GPU selection, set the environment variable `SQUAD_GPU` to `1` before launching.
- To change the cloud model order, set `GEMINI_MODELS` or `GROQ_MODELS` to a comma-separated list of supported IDs for your account. See the [Gemini model list](https://ai.google.dev/gemini-api/docs/models) and [Groq model list](https://console.groq.com/docs/models).
- To run the offline tests, open the project folder in a terminal and run `python -m unittest -v`.

## Desktop chat on Windows

Open the AI Squad shortcut. Use the same Python and Ollama setup as the terminal app. Everyone sends one message to Qwen and each enabled cloud provider in parallel. Pick a single provider to send only to it. Follow-ups include recent messages from the open chat, even when switching providers. Start a new chat before switching if you want to keep earlier messages private.

Manage models saves keys and enabled providers using Windows DPAPI under %LOCALAPPDATA%\AI Squad\desktop.dpapi. The desktop app restores them on startup. Programs running as your Windows user can potentially decrypt them. Enabling cloud providers can incur charges. The desktop app saves chats as plain JSON in sessions/desktop, separate from terminal debates. Use Manage models > Forget saved keys to remove both saved keys. Disabling a provider retains its key. The terminal uses separate session settings. The terminal launcher still supports debate mode.

## Desktop Debate

Select Debate and click the rebuttal count beside the model tabs to cycle through one, two or three rebuttal rounds. The default is one per question. Each participant first answers independently, then critiques its peers. In successive rounds they respond to objections, test edge cases and resolve tradeoffs. Long responses may be shortened in model prompts. Each completed response stays in the chat.

Participants vote independently for another opening participant or abstain. Self-votes and invalid ballots do not count. Gemini weighs the tally and arguments to write one answer, with Groq and then Qwen as backups. A tie or lack of votes leaves the decision to the final writer. A provider refusal stops further rounds.

With all models enabled, expect about 9, 11 or 13 cloud calls for one, two or three rebuttal rounds, plus local Qwen calls. Retries may increase usage. Each cloud provider receives recent context, participating models’ contributions and any shared memory allowed by your settings.

## Long-term memory

Open Memory in the sidebar. Write up to 1,200 characters of preferences, background or project notes and choose a scope. Off retains the note without including it in new prompts. Qwen only uses notes in direct Qwen conversations. All models includes notes in requests to selected models, including cloud debates. Forget removes the note and preserves the API keys. Notes use the same Windows-encrypted settings file as the keys. Chat transcripts are separate and can contain details repeated by models. Start a fresh chat after changing scope to avoid carrying older replies forward.

Use Ctrl+F to search local chats. Click a suggested topic to insert a draft. Copy last reply copies the most recent model response or completed verdict.

## Automatic memory

On new setups, the sidebar shows Auto · All models. Previously chosen memory settings are retained. Open the sidebar memory control to edit notes, enable automatic capture, or change recall permissions. All models shares saved notes with selected providers. Off stops capture and recall. Disabling just the checkbox stops capture but keeps recall active.

Local English patterns look for short statements in new user messages such as "My name is Alex", "I prefer brief answers", "My goal is to learn Python" and "I'm building a study planner". They do not scan old chats or replies. A new name, project name or main goal replaces its automatically captured counterpart. Other notes accumulate up to 1,200 characters. Use Undo for the latest update, or edit the notes to remove outdated details. Sensitive information filters are incomplete. Avoid entering secrets in chat. Normal chat transcripts are still saved separately.

## Offline PDF questions

Use Open PDF in the sidebar and choose a local text PDF. Ask about a term from the notes or request a specific page, such as "Summarize page 5". PDF page 1 is the first physical page, even if the document has a separate printed numbering scheme. Check the source passages shown below answers. This is keyword search with up to four excerpts per answer. Whole-document overviews sample passages and may miss information.

The reader uses the included compressed pypdf package and your installed local Ollama model. It does not copy notes, build a disk index, update memory or save PDF questions to chat history. Close PDF or press Escape when idle to clear the session. Only one PDF is open at a time. Use unlocked files up to 100 MB and 8 million extracted characters. Scans need OCR first. Images, formulas and complex tables may be missing or poorly extracted.

## Kaggle Qwen 2.5 14B

Start AI Squad GPU Lab on two Kaggle T4s. Run the existing model cell that loads the 14B model as net and its tokenizer as tok. Leave the notebook idle. Choose Run > Kaggle Jupyter Server and copy the VSCode Compatible URL. It grants access to run notebook code. Keep it private. In the desktop app click Kaggle, paste it into the masked field and connect. The client verifies both GPUs and sends generation jobs to that kernel with Jupyter history disabled. The session URL stays in process memory only. Reconnect after app or kernel restarts.

Connecting adds Kaggle to Everyone and Debate. Recent messages and All models memory can be sent there. Manage models > Kaggle 14B lets you disconnect. Disconnecting does not stop Kaggle GPU usage. Stop the notebook session on Kaggle when finished. With Kaggle connected, Open PDF asks which model to use for that document. No keeps everything local. Yes sends questions and up to four extracted passages per question, which may contain all the text of a short PDF. Do not send confidential materials.

## Smart Model Manager

The sidebar checks configured providers at startup and about once a minute while idle. Click the status timestamp to refresh. Green indicates a successful reply or a reachable model or notebook. Amber indicates standby, checking, working, busy, or a rate limit. Red flags connection and authentication failures. Gray means disabled or disconnected. Standby means Ollama is not currently answering and the app can try starting it on demand.

Checks use provider model lists, local Ollama tags and the connected Kaggle kernel status. They do not send chats, memory, PDF content or generation requests. Availability does not guarantee remaining inference quota. An idle Kaggle kernel may still need the GPU Lab setup cell rerun.

If a direct cloud request fails, the same prompt is retried locally once. Local-only questions are never redirected to cloud providers. Refusals do not trigger retries. Everyone continues without duplicate answers. Debates preserve prior contributions but skip failed participants for subsequent rounds. If only one remains, it gives a single answer without a vote. Availability checks can restore a recovered provider for the next turn. For an expired Kaggle URL reconnect via Manage models > Kaggle 14B.

## Local Streamlit chatbot

Install the optional browser interface with `python -m pip install -r requirements-streamlit.txt`, then run `streamlit run streamlit_app.py`. It reuses the existing provider settings and opens locally in your browser.
