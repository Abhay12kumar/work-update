# Work & Career Assistant (Local, Single App)

One local app, one command to run. Sidebar switches between two modes:

- **Work Assistant** — upload Word/Excel/PDF/txt/md files into folders, pick an agent
  (task assignment, status updates, MOM, client meeting prep, email writing, estimation,
  work triage & meeting coach, etc.), select files, ask a question. Also supports a daily
  email of a career-learning nugget based on that day's work.
- **Career Switch** — a separate, private planner for switching jobs abroad: profile,
  AI-generated phased plan, daily tasks/habits, ad-hoc Q&A, and progress tracking.

Both modes share the same AI setup (OpenAI or Claude, switchable live from the sidebar)
but keep their data completely separate on disk — nothing from Career Switch touches your
work files, and vice versa.

## 1. One-time setup (5 minutes)

**Requirements:** Python 3.9+.

1. Open a terminal in this folder.
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Create a `.env` file in this folder with your key(s) — add either or both, and switch
   between them anytime with the "AI Provider" dropdown in the sidebar:
   ```
   AI_PROVIDER=openai
   OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxx
   ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxxxxxxx
   ```
   `AI_PROVIDER` just sets which one is selected by default when the app opens — flip the
   dropdown to switch anytime, no restart needed. Or skip `.env` and paste a key into the
   sidebar each time (session only, not saved to disk).

## 2. Run it — one command

```
streamlit run app.py
```

Opens at `http://localhost:8501` — only accessible from your own machine.

## 3. Work Assistant mode

1. Sidebar → Mode → "Work Assistant"
2. Create a folder (PCP, MARTA, Client-X, Meetings...), upload files into it.
3. Main screen: select folder → select file(s) → pick an agent → type your question → Run.
4. Agents available: Task Assignment, Status Update to Management, Technical Suggestion,
   Client Meeting Prep, MOM, Professional Email Writing, Team Message Reply, Problem
   Statement/Troubleshooting, Requirement Clarification, Estimation & ETA, Work Triage &
   Meeting Coach, Career Growth - Daily Learning, General Q&A.

### Daily learning email (optional)
- Drop today's work files into the "Daily Learning" box in the sidebar (Work Assistant mode).
- In the evening, run:
  ```
  python daily_learning.py
  ```
  It uses those files (or asks you to type a one-line summary if you didn't add any), emails
  you one short career-learning nugget, and clears the folder for tomorrow.
- **Email setup**: add to `.env`:
  ```
  SMTP_USER=your_gmail_address@gmail.com
  SMTP_PASS=your_16_character_app_password
  TO_EMAIL=your_gmail_address@gmail.com
  ```
  Get a Gmail App Password: Google Account → Security → 2-Step Verification → App Passwords.
  This script runs unattended so it uses whichever `AI_PROVIDER` is set in `.env` (no dropdown
  available outside the app).
- **Automate it**: schedule `daily_learning.py` with Windows Task Scheduler or cron for a fixed
  evening time (e.g. 7 PM). Example cron line:
  ```
  0 19 * * * cd /full/path/to/work_assistant && /usr/bin/python3 daily_learning.py >> daily_learning.log 2>&1
  ```

## 4. Career Switch mode

1. Sidebar → Mode → "Career Switch"
2. **My Profile** — fill in current role, skills, target role/countries, timeline,
   constraints. Optionally click "What should I clarify?" for pointed follow-up questions.
3. **Generate My Plan** — produces a phased roadmap with concrete tasks.
4. **My Plan** — check off tasks as you complete them.
5. **Today** — next pending tasks, daily habits checklist, and a "Get today's content" button
   for a short learning/practice item tied to your current phase.
6. **Ask a Question** — anytime, for resume/interview/visa/negotiation/strategy questions.
   For visa/immigration specifics, treat answers as a general starting point and verify
   against the relevant country's official immigration site — rules change often.
7. **Progress** — completion %, streak, phase-by-phase breakdown.

## 5. Where your data lives

- Work Assistant files: `storage/<folder>/...`
- Career Switch data: `career_data/profile.json`, `career_data/plan.json`,
  `career_data/progress.json`
- All local, plain files on your machine. Nothing syncs anywhere. Every AI request goes
  directly to `api.openai.com` or `api.anthropic.com` using your own key.

## 6. Making changes

- **Work agents**: edit `work_agents.py` — each is a name + system prompt.
- **Career prompts**: edit `career_agents.py` — plan generation, daily content, Q&A tone.
- **Switch AI provider**: sidebar dropdown, live, no restart.
- **Change models**: in `.env`, set `OPENAI_MODEL=...` and/or `CLAUDE_MODEL=...`. Defaults
  are `gpt-4o` and `claude-sonnet-5`.
- **File reading issues**: `file_utils.py` has one small function per format
  (`_read_docx`, `_read_xlsx`, `_read_pdf`, `_read_plain`) — easy to isolate and fix.
