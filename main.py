"""AI Squad terminal chat. Run python main.py or use Start-AI-Squad.cmd."""

import argparse
import getpass
from pathlib import Path
import re
import sys

import debate
from providers import Router, Unavailable, Blocked

ROOT = Path(__file__).resolve().parent / "sessions"
HELP = """
  Type a topic to start. Follow-ups include the last question and final answer.
  /new          Start a fresh conversation
  /rounds 0-3   0 gives a direct answer, 1 gives a debate, 2 gives five turns
  /spicy        Toggle playful debate
  /resume       Open the latest debate in this mode and finish any missing turns
  /history      List saved debates. Use /resume 2 to open the second one
  /status       Show models, mode and settings
  /keys         Enter cloud keys privately for this session only
  /cloud        Enable configured Gemini and Groq models for new topics
  /local        Use only local Qwen for new topics
  /exit         Close AI Squad
"""


def clean(value):
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", value)


def show(answer):
    print(f"{clean(answer['role'])}  |  {clean(answer['provider'])} / {clean(answer['model'])}")
    print(clean(answer["text"]), flush=True)


def history(folder):
    return sorted(folder.glob("*.json"), reverse=True)


def status(router, rounds, spicy):
    print(f"Mode: {'Cloud with local backup' if router.cloud else 'Local only'}   "
          f"Rounds: {rounds}   Spicy: {'on' if spicy else 'off'}")
    print(f"Local: {router.local.model} via Ollama")
    for name, models in router.models.items():
        label = "key present" if router.keys.get(name) else "no key"
        print(f"{name} ({label}): {', '.join(models)}")


def enter_keys(router):
    if not sys.stdin.isatty():
        print("Open an interactive terminal to enter keys privately.")
        return
    print("Keys stay in memory until exit. Enter keeps a key, and - removes it.")
    for name in router.keys:
        value = getpass.getpass(f"{name} API key (hidden): ").strip()
        if value:
            router.keys[name] = "" if value == "-" else value
    router.cooldowns.clear()
    if not any(router.keys.values()):
        router.cloud = False
    print("Use /cloud to enable online replies. Use /status to check the mode.")


def cloud_mode(router):
    if not any(router.keys.values()):
        print("No cloud keys found. Use /keys or stay in local mode.")
        return False
    print("Cloud enabled. Questions and debate context may go to both configured providers.")
    print("Provider quotas and charges may apply. Use /local to switch back.")
    return True


def converse(args, router, root=ROOT):
    rounds, spicy, current = args.rounds, args.spicy, None
    router.cloud = args.cloud and cloud_mode(router)
    once = bool(args.topic or args.resume)
    if once and args.cloud and not router.cloud:
        print("Continuing locally.")
    if not once:
        print("\n  AI SQUAD    /    Builder  +  Challenger  +  Verdict\n")
        status(router, rounds, spicy)
        if not router.cloud:
            print("One local model plays all roles. Use /keys then /cloud for online debates.")
        print("\nEnter a question, /resume for the latest chat, or /help for commands.")
        print("Transcripts are saved on this computer in the sessions folder.")
    while True:
        folder = root / ("cloud" if router.cloud else "local")
        if once:
            line = "/resume" if args.resume else args.topic.strip()
        else:
            line = input("\nYou > ").strip()
        if not line:
            if once:
                return 1
            continue
        action, _, arg = line.partition(" ")
        action, arg = action.lower(), arg.strip()
        if action in ("/exit", "/quit", "exit", "quit"):
            return 0
        if action == "/help":
            print(HELP)
        elif action == "/status":
            status(router, rounds, spicy)
        elif action == "/new":
            current = None
            print("Fresh conversation.")
        elif action == "/spicy":
            spicy = not spicy
            print("Spicy mode", "on" if spicy else "off")
        elif action == "/rounds":
            if arg in ("0", "1", "2", "3"):
                rounds = int(arg)
                print(f"Each new question will get {2*rounds+1} replies.")
            else:
                print("Try /rounds 1")
        elif action == "/keys":
            before = router.cloud
            enter_keys(router)
            if before != router.cloud:
                current = None
        elif action in ("/local", "/cloud"):
            online = action == "/cloud" and cloud_mode(router)
            if online != router.cloud:
                current = None
            router.cloud = online
            status(router, rounds, spicy)
        elif action == "/history":
            files = history(folder)
            if not files:
                print("No debates saved in this mode yet.")
            for number, path in enumerate(files[:20], 1):
                try:
                    record = debate.load(path)
                    state = "done" if debate.complete(record) else "paused"
                    print(f"{number:>2}. {path.stem[:15]}  {state}  {clean(record['question'])[:65]}")
                except (ValueError, OSError):
                    print(f"{number:>2}. Unable to read this transcript.")
        elif action.startswith("/") and action != "/resume":
            print("Unknown command. Type /help for a list.")
        else:
            try:
                if action == "/resume":
                    files = history(folder)
                    if not files:
                        print("No saved debate in this mode yet.")
                        if once:
                            return 1
                        continue
                    if arg and (not arg.isascii() or not arg.isdigit() or len(arg) > 6
                                or not 1 <= int(arg) <= len(files)):
                        print("Use /history to find a valid number.")
                        continue
                    path = files[int(arg or 1)-1]
                    current = debate.load(path)
                    print(f"\nYou > {clean(current['question'])}")
                    for answer in current["answers"]:
                        show(answer)
                else:
                    if len(line) > 2500:
                        print("Please shorten the question to 2,500 characters.")
                        if once:
                            return 1
                        continue
                    previous = current if current and debate.complete(current) else None
                    current = debate.create(line, rounds, spicy, previous)
                    path = debate.new_path(folder)
                    debate.save(path, current)
                debate.run(current, path, router, show)
                print(f"\nSaved in {path.relative_to(root.parent)}")
            except Unavailable as error:
                print(f"\n{error}\nProgress saved. Use /resume to retry the missing turn.")
                if once:
                    return 1
            except Blocked as error:
                print(f"{error} Try a different question.")
                if once:
                    return 1
            except (OSError, ValueError):
                print("Could not read or save this chat. Check the sessions folder and disk space.")
                if once:
                    return 1
        if once:
            return 0


def main():
    parser = argparse.ArgumentParser(description="AI Squad | local debate with optional Gemini and Groq")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resume", action="store_true", help="Continue the latest debate in this mode")
    mode.add_argument("--topic", help="Discuss one question then exit")
    parser.add_argument("--rounds", type=int, default=1, choices=range(4))
    parser.add_argument("--spicy", action="store_true")
    parser.add_argument("--cloud", action="store_true", help="Allow Gemini and Groq when keys are available")
    args = parser.parse_args()
    router = Router()
    try:
        return converse(args, router)
    except (EOFError, KeyboardInterrupt):
        print("\nClosed. You can use /resume next time.")
        return 130
    finally:
        router.local.close()


if __name__ == "__main__":
    sys.exit(main())
