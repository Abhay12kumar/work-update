"""
Work & Career Assistant -- ONE app, ONE command to run, runs 100% locally.

    streamlit run app.py

Sidebar lets you switch between:
  - Work Assistant: upload files, pick an agent, ask questions, daily learning emails
  - Career Switch:  private abroad-job-switch planner, profile/plan/progress tracking

Both share the same AI Provider setup (OpenAI or Claude, switchable live).
"""
import os
import json
import re
from datetime import date, datetime

import streamlit as st

import ai_client
from work_agents import AGENTS as WORK_AGENTS, DEFAULT_AGENT as WORK_DEFAULT_AGENT
from file_utils import extract_text
from career_agents import (
    PROFILE_CLARIFY_PROMPT, PLAN_GENERATOR_PROMPT,
    DAILY_CONTENT_PROMPT, QUERY_SOLVER_PROMPT,
)
import career_storage

st.set_page_config(page_title="Work & Career Assistant", page_icon="🗂️", layout="wide")

STORAGE_DIR = os.path.join(os.path.dirname(__file__), "storage")
os.makedirs(STORAGE_DIR, exist_ok=True)


def slugify(text):
    slug = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_").lower()
    return slug or "result"


def build_followup_prompt(item, new_question):
    parts = []
    if item.get("context"):
        parts.append(f"Here is the file content originally used as context:\n\n{item['context']}")
    else:
        parts.append("No files were attached for this conversation.")

    convo_lines = [f"User: {item['question']}", f"Assistant: {item['answer']}"]
    for ex in item.get("thread", []):
        convo_lines.append(f"User: {ex['question']}")
        convo_lines.append(f"Assistant: {ex['answer']}")
    parts.append("Conversation so far:\n\n" + "\n\n".join(convo_lines))

    parts.append(
        f"User's follow-up question:\n{new_question}\n\n"
        "Answer the follow-up directly using the conversation above as context -- "
        "no need to repeat the full original structure, just address what's being asked."
    )
    return "\n\n---\n\n".join(parts)


def load_env_key(name):
    val = os.environ.get(name)
    if val:
        print(f"[DEBUG] {name} found in process env, prefix={val[:12]}... len={len(val)}")
        return val
    try:
        from dotenv import load_dotenv
        load_dotenv()
        val = os.environ.get(name)
        print(f"[DEBUG] {name} loaded from .env, prefix={(val or '')[:12]}... len={len(val or '')}")
        return val
    except ImportError:
        print(f"[DEBUG] {name} not found, python-dotenv not installed")
        return None


def call_ai(system_prompt, user_prompt, temperature=0.5):
    return ai_client.call_ai(
        system_prompt, user_prompt,
        provider=st.session_state.get("provider"),
        api_keys=st.session_state.get("api_keys", {}),
        temperature=temperature,
    )


# ============================================================
# SHARED SIDEBAR: mode switch + AI provider setup
# ============================================================
with st.sidebar:
    st.header("🗂️✈️ Assistant")
    mode = st.radio("Mode", ["Work Assistant", 
    # "Career Switch"
    ])

    st.divider()
    st.header("⚙️ AI Setup")

    default_provider = ai_client.get_default_provider()
    provider_label = st.selectbox(
        "AI Provider", ["OpenAI", "Claude"],
        index=0 if default_provider != "claude" else 1,
    )
    provider = "claude" if provider_label == "Claude" else "openai"
    st.session_state["provider"] = provider

    openai_key = load_env_key("OPENAI_API_KEY") or st.session_state.get("manual_openai_key", "")
    claude_key = load_env_key("ANTHROPIC_API_KEY") or st.session_state.get("manual_claude_key", "")

    if provider == "openai" and not openai_key:
        manual = st.text_input("OpenAI API key (this session only)", type="password")
        if manual:
            st.session_state["manual_openai_key"] = manual
            openai_key = manual
    elif provider == "claude" and not claude_key:
        manual = st.text_input("Claude (Anthropic) API key (this session only)", type="password")
        if manual:
            st.session_state["manual_claude_key"] = manual
            claude_key = manual

    active_key = openai_key if provider == "openai" else claude_key
    st.session_state["api_keys"] = {"openai": openai_key, "claude": claude_key}
    print(f"[DEBUG] provider={provider} active_key_prefix={(active_key or '')[:12]}... "
          f"manual_openai_in_session={bool(st.session_state.get('manual_openai_key'))}")

    if active_key:
        st.success(f"{provider_label} key loaded ✔️")
    else:
        st.warning(f"No {provider_label} key found. Add it to .env or paste it above.")

    st.divider()


# ============================================================
# MODE 1: WORK ASSISTANT
# ============================================================
def render_work_assistant():
    def list_folders():
        return sorted([f for f in os.listdir(STORAGE_DIR) if os.path.isdir(os.path.join(STORAGE_DIR, f))])

    def list_files(folder):
        folder_path = os.path.join(STORAGE_DIR, folder)
        if not os.path.isdir(folder_path):
            return []
        return sorted([f for f in os.listdir(folder_path) if not f.startswith(".")])

    with st.sidebar:
        st.header("📁 Folders")
        new_folder = st.text_input("Create new folder", placeholder="e.g. PCP, MARTA, Client-X")
        if st.button("Create folder") and new_folder.strip():
            os.makedirs(os.path.join(STORAGE_DIR, new_folder.strip()), exist_ok=True)
            st.success(f"Created folder: {new_folder.strip()}")
            st.rerun()

        folders = list_folders()
        if folders:
            upload_folder = st.selectbox("Upload files into folder", folders)
            uploaded = st.file_uploader(
                "Upload files", type=["txt", "md", "docx", "xlsx", "pdf"],
                accept_multiple_files=True, key="work_uploader",
            )
            if uploaded:
                for uf in uploaded:
                    dest = os.path.join(STORAGE_DIR, upload_folder, uf.name)
                    with open(dest, "wb") as f:
                        f.write(uf.getbuffer())
                st.success(f"Uploaded {len(uploaded)} file(s) to '{upload_folder}'")
                st.rerun()
        else:
            st.info("Create a folder first to start uploading files.")

        st.divider()
        st.header("📚 Daily Learning")
        st.caption("Drop today's work files here. Run daily_learning.py (manually or scheduled) "
                   "to email yourself a learning nugget tonight; it then clears this folder.")
        today_dir = os.path.join(STORAGE_DIR, "today")
        os.makedirs(today_dir, exist_ok=True)
        today_upload = st.file_uploader("Add today's files", type=["txt", "md", "docx", "xlsx", "pdf"],
                                         accept_multiple_files=True, key="today_uploader")
        if today_upload:
            for uf in today_upload:
                with open(os.path.join(today_dir, uf.name), "wb") as f:
                    f.write(uf.getbuffer())
            st.success(f"Added {len(today_upload)} file(s) for today's learning")
            st.rerun()
        current_today_files = [f for f in os.listdir(today_dir) if not f.startswith(".")]
        if current_today_files:
            st.caption(f"Queued: {', '.join(current_today_files)}")

    st.title("🗂️ Work Assistant")
    st.caption("Runs locally. Files and questions go directly to your chosen AI provider using your own key.")

    folders = list_folders()
    if not folders:
        st.info("👈 Create a folder and upload some files to get started.")
        return

    col1, col2 = st.columns([1, 1])
    with col1:
        selected_folder = st.selectbox("Folder", folders)
        files_in_folder = list_files(selected_folder)
        selected_files = st.multiselect(
            "Select file(s) to use as context",
            files_in_folder,
            default=files_in_folder if len(files_in_folder) <= 3 else [],
        )
    with col2:
        agent_name = st.selectbox("Agent (task type)", list(WORK_AGENTS.keys()),
                                   index=list(WORK_AGENTS.keys()).index(WORK_DEFAULT_AGENT))
        st.caption(WORK_AGENTS[agent_name][:180] + "...")

    question = st.text_area(
        "Your question / instruction",
        placeholder="e.g. Draft a status update to management based on these tickets, focus on PCP delays.",
        height=100,
    )

    run = st.button("▶️ Run", type="primary", use_container_width=True)

    if "work_history" not in st.session_state:
        st.session_state.work_history = []

    if run:
        active_key = st.session_state.get("api_keys", {}).get(provider)
        if not active_key:
            st.error(f"Please provide a {provider_label} API key in the sidebar first.")
        elif not question.strip():
            st.error("Please enter a question or instruction.")
        else:
            with st.spinner(f"Calling {provider_label}..."):
                system_prompt = WORK_AGENTS[agent_name]

                if selected_files:
                    context_blocks = []
                    for fname in selected_files:
                        fpath = os.path.join(STORAGE_DIR, selected_folder, fname)
                        text = extract_text(fpath)
                        context_blocks.append(f"===== FILE: {fname} =====\n{text}")
                    full_context = "\n\n".join(context_blocks)
                    user_prompt = f"Here is the file content to use as context:\n\n{full_context}\n\n---\n\nUser request:\n{question}"
                else:
                    full_context = ""
                    user_prompt = f"No files were attached for this request -- answer based on the request alone.\n\nUser request:\n{question}"

                try:
                    answer = call_ai(system_prompt, user_prompt, temperature=0.4)
                    st.session_state.work_history.insert(0, {
                        "agent": agent_name, "folder": selected_folder,
                        "files": selected_files, "question": question, "answer": answer,
                        "context": full_context, "thread": [],
                        "timestamp": datetime.now().strftime("%Y%m%d_%H%M%S"),
                    })
                except Exception as e:
                    st.error(f"AI call failed: {e}")


    if st.session_state.work_history:
        st.divider()
        latest = st.session_state.work_history[0]
        st.subheader("✅ Result")
        st.markdown(latest["answer"])

        for ex in latest.get("thread", []):
            st.markdown("---")
            st.markdown(f"**🙋 Follow-up:** {ex['question']}")
            st.markdown(ex["answer"])

        with st.form("followup_form", clear_on_submit=True):
            followup_q = st.text_input(
                "Ask a follow-up about this result",
                placeholder="e.g. Can you shorten this for a Slack message instead?",
            )
            followup_submit = st.form_submit_button("Ask")

        if followup_submit and followup_q.strip():
            with st.spinner(f"Calling {provider_label}..."):
                try:
                    followup_prompt = build_followup_prompt(latest, followup_q.strip())
                    followup_answer = call_ai(WORK_AGENTS[latest["agent"]], followup_prompt, temperature=0.4)
                    latest.setdefault("thread", []).append({"question": followup_q.strip(), "answer": followup_answer})
                    st.rerun()
                except Exception as e:
                    st.error(f"AI call failed: {e}")

        full_answer_text = latest["answer"] + "".join(
            f"\n\n---\nFollow-up: {ex['question']}\n\n{ex['answer']}" for ex in latest.get("thread", [])
        )
        timestamp = latest.get("timestamp", datetime.now().strftime("%Y%m%d_%H%M%S"))
        file_name = f"{slugify(latest['agent'])}_{timestamp}.txt"
        st.download_button("Download as .txt", full_answer_text, file_name=file_name)

        if len(st.session_state.work_history) > 1:
            with st.expander(f"Show previous results ({len(st.session_state.work_history) - 1})"):
                for item in st.session_state.work_history[1:]:
                    st.markdown(f"**[{item['agent']}]** on `{', '.join(item['files'])}`")
                    st.markdown(f"*Q: {item['question']}*")
                    st.markdown(item["answer"])
                    st.divider()

        if st.button("🗑️ Clear history"):
            st.session_state.work_history = []
            st.rerun()


# ============================================================
# MODE 2: CAREER SWITCH
# ============================================================
def parse_plan_json(raw_text):
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("```")[1]
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
    return json.loads(cleaned.strip())


def render_career_switch():
    profile = career_storage.load_profile()
    plan = career_storage.load_plan()

    with st.sidebar:
        page = st.radio("Career section", ["1. My Profile", "2. My Plan", "3. Today", "4. Ask a Question", "5. Progress"])
        progress = career_storage.load_progress()
        st.metric("🔥 Streak", f"{progress.get('streak', 0)} days")

    if page == "1. My Profile":
        st.title("✈️ Career Switch")
        st.caption("Private and local -- focused on switching to a higher-paying role within India in the next 6 months.")
        st.subheader("Step 1: Your Profile")

        with st.form("profile_form"):
            current_role = st.text_input("Current role/title", profile.get("current_role", ""))
            years_exp = st.text_input("Years of experience (in tech)", profile.get("years_exp", ""))
            non_it_background = st.text_input(
                "Educational background (e.g. non-IT degree/field, or 'no formal degree')",
                profile.get("non_it_background", "")
            )
            self_taught_story = st.text_area(
                "How you taught yourself tech (courses, projects, on-the-job learning) -- brief story",
                profile.get("self_taught_story", ""), height=80
            )
            tech_skills = st.text_area("Key skills / tech stack", profile.get("tech_skills", ""), height=80)
            portfolio_notes = st.text_input(
                "Portfolio/GitHub/certifications you already have (or 'none yet')",
                profile.get("portfolio_notes", "")
            )

            target_role = st.text_input("Target role / title you're aiming for", profile.get("target_role", ""))

            col_a, col_b = st.columns(2)
            with col_a:
                starting_salary = st.text_input("Starting salary (when you began, per month)", profile.get("starting_salary", ""))
                current_ctc = st.text_input("Current CTC (per month or LPA)", profile.get("current_ctc", ""))
                notice_period = st.text_input("Notice period", profile.get("notice_period", ""))
            with col_b:
                target_ctc = st.text_input("Target CTC (per month or LPA)", profile.get("target_ctc", ""))
                timeline = st.text_input("Target timeline", profile.get("timeline", "6 months"))
                daily_time = st.text_input("Time you can commit per day", profile.get("daily_time", ""))

            company_preference = st.text_input(
                "Company type preference (Product / Service / Startup / MNC / Any)",
                profile.get("company_preference", "")
            )
            weak_areas = st.text_area(
                "Areas you feel need work (communication, specific tech skills, interview confidence, handling questions about your background, etc.)",
                profile.get("weak_areas", ""), height=80
            )
            referral_network = st.text_area(
                "Existing network / contacts (leave blank if none)",
                profile.get("referral_network", ""), height=60
            )
            constraints = st.text_area(
                "Other notes/constraints",
                profile.get("constraints", ""), height=80
            )
            submitted = st.form_submit_button("Save Profile")

        if submitted:
            profile.update({
                "current_role": current_role, "years_exp": years_exp,
                "non_it_background": non_it_background, "self_taught_story": self_taught_story,
                "tech_skills": tech_skills, "portfolio_notes": portfolio_notes,
                "target_role": target_role, "starting_salary": starting_salary,
                "current_ctc": current_ctc, "target_ctc": target_ctc,
                "notice_period": notice_period, "timeline": timeline, "daily_time": daily_time,
                "company_preference": company_preference, "weak_areas": weak_areas,
                "referral_network": referral_network, "constraints": constraints,
                "updated_at": date.today().isoformat(),
            })
            career_storage.save_profile(profile)
            st.success("Profile saved.")

        st.divider()
        st.subheader("Not sure what's missing? Get clarifying questions")
        if st.button("🔍 What should I clarify about my situation?"):
            try:
                q = call_ai(PROFILE_CLARIFY_PROMPT, json.dumps(profile))
                st.session_state["clarify_questions"] = q
            except Exception as e:
                st.error(f"AI call failed: {e}")
        if "clarify_questions" in st.session_state:
            st.markdown(st.session_state["clarify_questions"])
            st.caption("Answer these in the notes boxes above and re-save your profile.")

        st.divider()
        st.subheader("Step 2: Generate Your 6-Month Plan")
        if st.button("🚀 Generate / Regenerate My Plan", type="primary"):
            if not profile.get("current_role"):
                st.error("Save your profile first.")
            else:
                with st.spinner("Building your plan..."):
                    try:
                        raw = call_ai(PLAN_GENERATOR_PROMPT, json.dumps(profile), temperature=0.5)
                        new_plan = parse_plan_json(raw)
                        career_storage.save_plan(new_plan)
                        st.success("Plan generated! Go to 'My Plan' in the sidebar.")
                    except Exception as e:
                        st.error(f"Couldn't generate/parse the plan: {e}")

    elif page == "2. My Plan":
        st.title("📋 My Plan")
        if not plan:
            st.info("No plan yet. Go to 'My Profile' and generate one.")
        else:
            st.subheader(plan.get("target_role", ""))
            st.caption(", ".join(plan.get("target_countries", [])))
            st.markdown(f"**Assessment:** {plan.get('summary', '')}")

            st.markdown("**Daily habits (do these every day):**")
            for h in plan.get("daily_habits", []):
                st.markdown(f"- {h}")

            st.divider()
            progress = career_storage.load_progress()
            done_map = progress.get("task_done", {})

            for phase in plan.get("phases", []):
                with st.expander(f"**{phase['name']}** — {phase.get('goal', '')}", expanded=False):
                    for task in phase.get("tasks", []):
                        tid = task["id"]
                        is_done = tid in done_map
                        checked = st.checkbox(f"{task['title']}", value=is_done, key=f"task_{tid}")
                        st.caption(task.get("description", ""))
                        if checked and not is_done:
                            done_map[tid] = date.today().isoformat()
                            progress["task_done"] = done_map
                            career_storage.touch_streak(progress)
                            career_storage.save_progress(progress)
                            st.rerun()
                        elif not checked and is_done:
                            del done_map[tid]
                            progress["task_done"] = done_map
                            career_storage.save_progress(progress)
                            st.rerun()

    elif page == "3. Today":
        st.title("📅 Today")
        if not plan:
            st.info("No plan yet. Go to 'My Profile' and generate one first.")
        else:
            today_str = date.today().isoformat()
            progress = career_storage.load_progress()
            done_map = progress.get("task_done", {})

            st.subheader("Next up in your plan")
            pending = []
            for phase in plan.get("phases", []):
                for task in phase.get("tasks", []):
                    if task["id"] not in done_map:
                        pending.append((phase["name"], task))
            if not pending:
                st.success("🎉 All plan tasks complete! Consider regenerating your plan for the next stage.")
            else:
                for phase_name, task in pending[:3]:
                    st.markdown(f"**{task['title']}** _({phase_name})_")
                    st.caption(task.get("description", ""))

            st.divider()
            st.subheader("Daily habits")
            habits = plan.get("daily_habits", [])
            habit_log = progress.get("daily_habits_log", {})
            today_done = set(habit_log.get(today_str, []))
            for i, h in enumerate(habits):
                checked = st.checkbox(h, value=i in today_done, key=f"habit_{i}")
                if checked:
                    today_done.add(i)
                else:
                    today_done.discard(i)
            if st.button("Save today's habits"):
                habit_log[today_str] = sorted(today_done)
                progress["daily_habits_log"] = habit_log
                career_storage.touch_streak(progress)
                career_storage.save_progress(progress)
                st.success("Saved.")
                st.rerun()

            st.divider()
            st.subheader("📖 Today's learning")
            if st.button("Get today's content"):
                context = {"profile": profile, "next_tasks": [t.get("title") for _, t in pending[:2]]}
                try:
                    with st.spinner("Preparing today's content..."):
                        content = call_ai(DAILY_CONTENT_PROMPT, json.dumps(context), temperature=0.6)
                        st.session_state["today_content"] = content
                except Exception as e:
                    st.error(f"AI call failed: {e}")
            if "today_content" in st.session_state:
                st.markdown(st.session_state["today_content"])

    elif page == "4. Ask a Question":
        st.title("💬 Ask a Question")
        st.caption("Ask anything about your job search, resume, interviews, visas, negotiation, strategy.")
        question = st.text_area("Your question", height=100)
        if st.button("Ask", type="primary"):
            if not question.strip():
                st.error("Type a question first.")
            else:
                context = {"profile": profile, "plan_summary": plan.get("summary", "")}
                try:
                    with st.spinner("Thinking..."):
                        answer = call_ai(
                            QUERY_SOLVER_PROMPT,
                            f"Context: {json.dumps(context)}\n\nQuestion: {question}",
                            temperature=0.4
                        )
                        progress = career_storage.load_progress()
                        progress.setdefault("query_log", []).append({
                            "date": date.today().isoformat(), "question": question, "answer": answer
                        })
                        career_storage.touch_streak(progress)
                        career_storage.save_progress(progress)
                        st.markdown(answer)
                except Exception as e:
                    st.error(f"AI call failed: {e}")

        progress = career_storage.load_progress()
        past = progress.get("query_log", [])
        if past:
            with st.expander(f"Past questions ({len(past)})"):
                for item in reversed(past[-20:]):
                    st.markdown(f"**[{item['date']}] {item['question']}**")
                    st.markdown(item["answer"])
                    st.divider()

    elif page == "5. Progress":
        st.title("📊 Progress")
        if not plan:
            st.info("No plan yet.")
        else:
            progress = career_storage.load_progress()
            done_map = progress.get("task_done", {})
            all_tasks = [t for phase in plan.get("phases", []) for t in phase.get("tasks", [])]
            total = len(all_tasks)
            done = len([t for t in all_tasks if t["id"] in done_map])

            c1, c2, c3 = st.columns(3)
            c1.metric("Tasks completed", f"{done}/{total}")
            c2.metric("🔥 Streak", f"{progress.get('streak', 0)} days")
            c3.metric("Questions asked", len(progress.get("query_log", [])))

            if total:
                st.progress(done / total)

            st.divider()
            st.subheader("By phase")
            for phase in plan.get("phases", []):
                tasks = phase.get("tasks", [])
                phase_done = len([t for t in tasks if t["id"] in done_map])
                st.markdown(f"**{phase['name']}**: {phase_done}/{len(tasks)}")
                if tasks:
                    st.progress(phase_done / len(tasks))


# ============================================================
# ROUTER
# ============================================================
if mode == "Work Assistant":
    render_work_assistant()
else:
    render_career_switch()
