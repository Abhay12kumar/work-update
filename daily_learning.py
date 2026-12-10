"""
Daily Learning sender -- run manually or schedule it once a day (evening).

What it does:
1. Looks in storage/today/ for any files you dropped in (tickets, notes, exports, etc.)
   - If files are found, it uses them as "what I worked on today"
   - If the folder is empty, it asks you to type a quick one-line summary instead
2. Sends that to the OpenAI API using the "Career Growth - Daily Learning" agent prompt
3. Emails you the result -- opens as a phone notification via your mail app

Run manually:
    python daily_learning.py

Schedule it (see README for exact steps):
    - Windows: Task Scheduler, daily trigger, action = run this command
    - Mac/Linux: cron, e.g. 0 19 * * * (7pm daily)

After running once, it clears storage/today/ so tomorrow starts fresh.
"""
import os
import sys
import glob

from dotenv import load_dotenv

import ai_client
from work_agents import AGENTS
from file_utils import extract_text
from email_utils import send_email

load_dotenv()

STORAGE_DIR = os.path.join(os.path.dirname(__file__), "storage")
TODAY_DIR = os.path.join(STORAGE_DIR, "today")
os.makedirs(TODAY_DIR, exist_ok=True)

AGENT_PROMPT = AGENTS["Career Growth - Daily Learning"]


def get_today_context():
    files = [f for f in glob.glob(os.path.join(TODAY_DIR, "*")) if os.path.isfile(f)]
    if files:
        blocks = []
        for f in files:
            text = extract_text(f)
            blocks.append(f"===== FILE: {os.path.basename(f)} =====\n{text}")
        return "\n\n".join(blocks), files
    else:
        summary = input("No files found in storage/today/. Type a quick one-line summary of what you worked on today: ").strip()
        if not summary:
            summary = "No specific summary provided -- infer from general Tech Lead responsibilities " \
                       "(team management, client delivery, AI platform / PCP work, Azure cloud, security remediation)."
        return summary, []


def main():
    provider = ai_client.get_default_provider()
    key_env_name = "ANTHROPIC_API_KEY" if provider == "claude" else "OPENAI_API_KEY"
    if not os.environ.get(key_env_name):
        print(f"ERROR: {key_env_name} not found in .env (AI_PROVIDER is set to '{provider}')")
        sys.exit(1)

    context, files_used = get_today_context()

    nugget = ai_client.call_ai(
        AGENT_PROMPT,
        f"Here's what I worked on today:\n\n{context}",
        provider=provider,
        temperature=0.6,
    )

    print("\n--- Today's Learning ---\n")
    print(nugget)
    print()

    try:
        send_email(subject="📚 Your Daily Learning", body=nugget)
        print("Sent to your email/phone ✔️")
    except Exception as e:
        print(f"Could not send email: {e}")
        print("(The learning nugget above was still generated, just not emailed.)")

    # Clean up today's folder so tomorrow starts fresh
    for f in files_used:
        try:
            os.remove(f)
        except OSError:
            pass


if __name__ == "__main__":
    main()
