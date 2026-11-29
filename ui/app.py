# --------------------------------------------------------------
# app.py – Streamlit-интерфейс проекта «Dr. House» (роль D), на английском
#          подключён к настоящему движку через ui/backend.py
#          Streamlit UI for "Dr. House" (role D), wired to the real engine
#
# Запуск из корня проекта / Run from the project root:
#     python -m streamlit run ui/app.py
# --------------------------------------------------------------
from html import escape
import re
from datetime import date
from hashlib import sha256

import streamlit as st
import streamlit.components.v1 as components

import backend

# --------------------------------------------------------------
# 0️⃣  Настройки страницы
# --------------------------------------------------------------
st.set_page_config(
    page_title="Dr. House | Diagnostic board",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --------------------------------------------------------------
# Защита от переводчиков страниц (Google Translate и т.п.).
# Переводчик заменяет текстовые узлы своими <font>, и React падает с
# "NotFoundError: removeChild / insertBefore". Этот скрипт (из iframe того же
# origin) учит DOM молча пропускать такие операции — известный обходной путь для React.
# Guard against page translators (Google Translate etc.): they swap text nodes for
# their own <font> wrappers and React crashes with "removeChild / insertBefore".
# The script patches the parent page's DOM to skip such operations quietly.
# --------------------------------------------------------------
components.html(
    """
    <script>
    (function () {
      var w = window.parent;
      if (!w || w.__drHouseDomGuard) { return; }
      w.__drHouseDomGuard = true;
      var proto = w.Node.prototype;
      var removeChild = proto.removeChild;
      proto.removeChild = function (child) {
        if (child.parentNode !== this) { return child; }
        return removeChild.apply(this, arguments);
      };
      var insertBefore = proto.insertBefore;
      proto.insertBefore = function (newNode, referenceNode) {
        if (referenceNode && referenceNode.parentNode !== this) {
          return insertBefore.call(this, newNode, null);
        }
        return insertBefore.apply(this, arguments);
      };
    })();
    </script>
    """,
    height=0,
)


# ----------  CSS‑стили -------------------------------------------------
st.markdown(
    """
    <style>
    /* Hide Streamlit's deployment button and app menu for the demo. */
    [data-testid="stAppDeployButton"],
    [data-testid="stMainMenu"],
    #MainMenu,
    .stDeployButton {
        display: none !important;
    }
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"]{background:#f4f7f8;color:#233b49;}
    .stApp, .stApp p, .stApp li, .stApp button, .stApp label{font-family:"Segoe UI","Helvetica Neue",Arial,sans-serif;}
    [data-testid="stHeader"]{display:none!important;}
    [data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"]{display:none;}
    .block-container{max-width:1720px;padding:1.5rem 3rem 2rem;}
    [data-testid="stMarkdownContainer"]{color:#233b49;}
    [data-testid="stHorizontalBlock"]{gap:1.5rem;}
    .brand{display:flex;align-items:center;gap:11px;min-height:48px;padding:6px 0;margin-bottom:12px;overflow:visible;}
    .brand-mark{background:#087f75;width:36px;height:36px;min-width:36px;flex:0 0 36px;display:inline-block;position:relative;border-radius:10px;overflow:visible;}
    .brand-name{color:#183d4a;font-size:21px;font-weight:750;line-height:1.2;letter-spacing:-.6px;}
    .brand-detail{color:#567380;font-size:11px;letter-spacing:1.3px;margin-left:7px;}
    .title{color:#193b4b;font-size:clamp(26px,2.3vw,36px);font-weight:750;line-height:1.25;
           letter-spacing:-1.2px;margin:0 0 6px;}
    [data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p{
        color:#526e7b;font-size:14px;line-height:1.6;}
    .stButton>button{background:#087f75;color:#fff!important;border:1px solid #087f75;
        padding:10px 18px;border-radius:8px;min-height:44px;font-size:14px;font-weight:600;
        box-shadow:0 2px 4px #0a554310;}
    .stButton>button:hover{background:#066b62;color:#fff!important;border-color:#066b62;}
    .st-key-reset button{background:#fff;color:#4c6875!important;border-color:#cedce2;box-shadow:none;}
    .st-key-reset button:hover{background:#eaf1f4;color:#234252!important;border-color:#9db6c3;}
    .phase{display:flex;align-items:center;gap:10px;border:1px solid #d9e5e9;background:#edf3f6;
          color:#526e7c;border-radius:8px;padding:11px 15px;font-size:13px;line-height:1.6;margin:0;}
    .phase.after{background:#e9f5ef;border-color:#cce5d7;color:#256249;}
    .section{display:flex;align-items:center;gap:10px;font-size:20px;font-weight:750;color:#21404d;
            letter-spacing:-.4px;margin:0 0 12px;}
    .section-number{font-size:11px;font-weight:650;letter-spacing:.5px;color:#6a848d;
                    padding:5px 7px;border:1px solid #dbe5e8;border-radius:5px;background:#edf2f4;}
    .card{background:#fff;color:#304957;border:1px solid #dce6e9;border-radius:11px;
          padding:20px 21px;margin-bottom:10px;box-shadow:0 3px 12px #173b4a04;font-size:15px;line-height:1.7;
          overflow-wrap:anywhere;}
    .patient-card{display:flex;align-items:center;gap:13px;}
    .patient-avatar{display:flex;align-items:center;justify-content:center;width:43px;height:43px;
                    flex-shrink:0;background:#eaf3f2;color:#24786d;border-radius:11px;font-size:16px;font-weight:750;}
    .patient-title{font-size:18px;font-weight:700;color:#234350;}
    .patient-id{font-size:12px;color:#607986;margin-top:3px;}
    .subheading{color:#536f7d;font-size:11px;font-weight:700;letter-spacing:1.2px;
                text-transform:uppercase;margin:13px 0 6px;}
    .finding{display:flex;align-items:flex-start;justify-content:space-between;gap:10px;
             padding:10px 0;border-bottom:1px solid #e1e9ec;font-size:15px;line-height:1.6;}
    .finding-label{color:#2c4957;}
    .source{background:#e8eff2;color:#4c6877;border-radius:5px;padding:3px 7px;font-size:11px;white-space:nowrap;}
    .treatment{font-size:14px;color:#506b79;line-height:1.7;padding:4px 0;}
    .treatment span{color:#8a5936;font-size:12px;}
    .anchor{background:#edf4f9;border-color:#d4e3ed;border-left:3px solid #5b91b3;}
    .anchor.rejected{background:#fff5ec;border-color:#efdfcd;border-left-color:#c18b53;}
    .anchor-top{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:7px;}
    .anchor-caption{color:#4a6e86;font-size:11px;letter-spacing:1px;text-transform:uppercase;font-weight:700;}
    .anchor-status{font-size:12px;font-weight:650;color:#477896;white-space:nowrap;}
    .rejected .anchor-status{color:#9b652f;}
    .anchor-name{font-size:17px;font-weight:700;}
    .anchor-unexplained{font-size:13px;line-height:1.65;color:#526d7f;margin-top:8px;}
    .legend{display:flex;flex-wrap:wrap;gap:7px 14px;color:#526c79;font-size:12px;margin:0 0 10px;}
    .legend span{display:inline-flex;align-items:center;gap:4px;}
    .legend i{width:7px;height:7px;display:inline-block;border-radius:50%;}
    .hypo{border-left:3px solid #d4dfe3;}
    .hypo.rank-1{border-color:#9bc8bd;border-left:3px solid #168575;box-shadow:0 3px 12px #167c5a08;}
    .hypo-heading{display:flex;align-items:flex-start;justify-content:space-between;gap:14px;margin-bottom:13px;}
    .score{color:#5b7480;font-size:32px;font-weight:750;line-height:1.1;letter-spacing:-.8px;white-space:nowrap;}
    .score small{font-size:14px;margin-left:2px;}
    .rank-1 .score{color:#0b7f6c;}
    .score-track{background:#e6eef0;height:7px;border-radius:5px;margin:14px 0 0;overflow:hidden;}
    .score-fill{background:#abc0c6;height:100%;border-radius:5px;}
    .rank-1 .score-fill{background:#168575;}
    .symptom-chips{display:flex;flex-wrap:wrap;gap:7px;}
    .chip{display:inline-flex;align-items:baseline;gap:5px;font-size:13px;line-height:1.5;
          border:1px solid transparent;border-radius:6px;padding:5px 8px;}
    .chip.explains{background:#e8f5ed;border-color:#cfe6d7;color:#285f43;}
    .chip.contradicts{background:#fff0eb;border-color:#efcfc3;color:#964b36;}
    .chip.unexplained{background:#f0f4f6;border-color:#dde5e9;color:#536b78;}
    .evidence-step{display:flex;gap:11px;align-items:flex-start;background:#fff;
                   border:1px solid #dfe7ea;border-radius:9px;padding:12px 13px;
                   margin-bottom:8px;font-size:13px;line-height:1.75;}
    .step-number{display:flex;align-items:center;justify-content:center;width:22px;height:22px;
                 border-radius:50%;background:#ecf3f4;color:#63818a;font-size:9px;font-weight:700;
                 flex-shrink:0;margin-top:1px;}
    .next-step{background:#eaf5f0;border-color:#cee5d9;color:#346451;font-size:12px;}
    .conflict{background:#fff6eb;border-color:#efdfc7;color:#866242;font-size:12px;}
    .timeline{color:#476875;border:1px solid #dce6e9;background:#fff;border-radius:9px;
              padding:15px 16px;font-size:14px;line-height:1.65;margin-top:6px;}
    .timeline-event{display:flex;gap:12px;align-items:baseline;padding:5px 0;}
    .timeline-date{color:#5c7684;font-size:11px;flex-shrink:0;min-width:76px;}
    .timeline-event.pharmacy{color:#167662;}
    .footer{border-top:1px solid #dce6e9;padding-top:13px;margin-top:22px;font-size:10px;
            color:#7d9098;display:flex;justify-content:space-between;gap:12px;}
    @media (max-width:1100px){.block-container{padding-left:1.5rem;padding-right:1.5rem;}
                               [data-testid="stHorizontalBlock"]{gap:1rem;}.card{padding:14px;}.source{white-space:normal;}
                               .brand-detail{letter-spacing:.5px;}}
    @media (max-width:700px){.block-container{padding:1.5rem 1rem;}.brand-detail{display:none;}
                              .phase,.footer{flex-wrap:wrap;}.phase-separator{display:none;}
                              .section{margin-top:14px;}}
    /* A drawn cross avoids font-dependent clipping of the logo glyph. */
    .brand-mark::before,.brand-mark::after{content:"";position:absolute;background:#fff;border-radius:1px;top:50%;left:50%;transform:translate(-50%,-50%);}
    .brand-mark::before{width:16px;height:3px;}
    .brand-mark::after{width:3px;height:16px;}
    .stButton>button p,.stButton>button [data-testid="stMarkdownContainer"]{color:inherit!important;font-size:14px;}
    .stButton>button:focus-visible{outline:3px solid #80c4ba;outline-offset:3px;}
    .hypo-heading b{font-size:17px;line-height:1.5;font-weight:700;}
    .hypo-heading{margin-bottom:15px;}
    .previous-score{font-size:12px;line-height:1.6;color:#5b7482;margin-top:11px;}
    [data-testid="stSelectbox"] label p{font-size:13px;color:#526d7c;}
    [data-testid="stSelectbox"] [data-baseweb="select"]>div{background:#fff;color:#233f4d;border-color:#cedce3;border-radius:9px;min-height:44px;}
    [data-testid="stMarkdownContainer"] hr{margin:.5rem 0 1rem;border-color:#dae4e9;}
    /* Scope denser row spacing to the patient and hypothesis columns. */
    [data-testid="stColumn"]:has(.patient-card) [data-testid="stVerticalBlock"],
    [data-testid="stColumn"]:has(.hypo) [data-testid="stVerticalBlock"]{gap:.6rem;}
    /* Keep the two action buttons together at their natural widths. */
    [data-testid="stHorizontalBlock"]:has(.st-key-add){gap:12px;flex-wrap:wrap;}
    [data-testid="stHorizontalBlock"]:has(.st-key-add)>[data-testid="stColumn"]{flex:0 1 auto!important;width:auto!important;min-width:0!important;}
    /* Integration additions (B): verdict colours, badges, revealed rows. */
    .anchor.doubtful{background:#fdf8e8;border-color:#efe3bd;border-left-color:#c9a227;}
    .anchor.doubtful .anchor-status{color:#8a6d12;}
    .anchor.supported{background:#eaf6ef;border-color:#cfe6d7;border-left-color:#3d8b60;}
    .anchor.supported .anchor-status{color:#2f6f4c;}
    .anchor.unknown{background:#f2f4f5;border-color:#dfe5e8;border-left-color:#94a4ad;}
    .badge{display:inline-block;font-size:11px;font-weight:650;border-radius:5px;padding:2px 7px;margin-left:6px;vertical-align:middle;}
    .badge.missing{background:#fdf3dc;color:#8a6212;border:1px solid #efdcae;}
    .finding.new{background:#eef8f2;border-radius:6px;padding-left:6px;padding-right:6px;}
    .finding.new .finding-label{color:#1d6a4c;font-weight:600;}
    .unscored{color:#6b808a;font-size:12px;line-height:1.6;margin:6px 0 10px;}
    .explanation{font-size:14px;color:#2f4a57;background:#f7fafb;}
    .reason{font-size:12px;color:#5f7782;}
    /* Doctor's note form: readable in any OS theme (light inputs, teal submit button, clear alerts). */
    .stTextArea textarea,[data-testid="stDateInput"] input{background:#fff!important;color:#233b49!important;-webkit-text-fill-color:#233b49!important;caret-color:#087f75;}
    .stTextArea textarea::placeholder{color:#7a929d!important;-webkit-text-fill-color:#7a929d!important;}
    /* Rounded border like the date field: clip the square textarea so it does not cover the corners. */
    [data-testid="stTextAreaRootElement"]{background:#fff!important;border-radius:8px;overflow:hidden;}
    .stTextArea textarea{background:transparent!important;border-radius:8px;}
    .stFormSubmitButton>button{background:#087f75!important;color:#fff!important;border:1px solid #087f75!important;padding:10px 18px;border-radius:8px;min-height:44px;font-weight:600;}
    .stFormSubmitButton>button:hover{background:#066b62!important;border-color:#066b62!important;}
    .stFormSubmitButton>button p{color:#fff!important;}
    [data-testid="stForm"]{background:#fff;border-color:#dce6e9!important;border-radius:11px;}
    [data-testid="stAlert"] p,[data-testid="stAlert"] div{color:#5c4a1e!important;}
    [data-testid="stAlertContentError"] p,[data-testid="stAlertContentError"] div{color:#8a2d1f!important;}
    /* Demo storytelling: rank movement and newly linked evidence. */
    .hypo{padding:21px 22px;}
    .hypo.rank-1{background:linear-gradient(135deg,#ffffff 50%,#f1faf6);box-shadow:0 5px 18px #167c5a0a;}
    .hypo-heading{margin-bottom:14px;}
    .hypo-heading b{display:block;font-size:17px;line-height:1.45;}
    .hypo-name{flex:1;min-width:0;}
    .hypo-kicker{font-size:10px;font-weight:700;letter-spacing:1.2px;color:#0a7865;text-transform:uppercase;margin-bottom:7px;}
    .hypo-badges{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:9px;}
    .hypo-badges:empty{display:none;}
    .hypo-badges .badge{margin:0;}
    .rank-change{display:inline-flex;align-items:center;gap:5px;border-radius:5px;padding:4px 7px;font-size:11px;line-height:1.4;font-weight:650;border:1px solid #dce6e9;}
    .rank-change.up{background:#e4f4eb;border-color:#c8e5d4;color:#246746;}
    .rank-change.down{background:#fff2e9;border-color:#eedbca;color:#92562c;}
    .rank-change.same{background:#eff3f5;border-color:#dde5e9;color:#627883;}
    .score-caption{font-size:9px;font-weight:600;letter-spacing:.8px;color:#627c86;text-align:right;margin-top:6px;}
    .previous-score{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-top:12px;font-size:12px;}
    .previous-score strong{font-weight:600;color:#506b78;}
    .comparison-note{color:#657f89;font-size:11px;margin:0 0 10px;line-height:1.6;}
    .finding.new{background:#e9f7ef;border:1px solid #c6e5d2;border-left:3px solid #22845c;border-radius:8px;padding:11px 10px;margin:6px 0;}
    .finding.new .finding-label{color:#205f43;font-weight:650;}
    .finding-meta{display:flex;flex-wrap:wrap;justify-content:flex-end;align-items:center;gap:5px;flex-shrink:0;max-width:40%;}
    .new-label{font-size:9px;font-weight:750;letter-spacing:.6px;background:#25734e;color:white;border-radius:4px;padding:3px 5px;}
    .timeline-event.pharmacy{border-left:3px solid #67b18f;background:#edf8f1;padding:8px;margin:4px -5px;border-radius:5px;}
    .evidence-step{padding:15px;font-size:14px;line-height:1.85;}
    .evidence-step .step-number{width:25px;height:25px;font-size:11px;background:#edf4f3;color:#527a70;border:1px solid #dbe8e1;}
    .evidence-code{background:transparent;color:#264c5a;font-weight:650;padding:0;}
    .evidence-date{display:inline;background:#eaf3f8;color:#345f7d;border-radius:4px;padding:2px 5px;font-size:.9em;white-space:nowrap;}
    .conflict{border-left:3px solid #cb9a5e;}
    .next-step{border-left:3px solid #389b78;}
    .reason{font-size:13px;line-height:1.8;}
    .score-fill.animate{animation:score-update 850ms cubic-bezier(.2,.7,.2,1) both;}
    @keyframes score-update{from{width:var(--previous-width);}to{width:var(--current-width);}}
    @media(prefers-reduced-motion:reduce){.score-fill.animate{animation:none;}}
    @media(max-width:1100px){.hypo{padding:17px;}.hypo-heading b{font-size:16px;}.evidence-step{padding:12px;font-size:13px;}}
    .note-intro{color:#567480;font-size:13px;line-height:1.7;margin-bottom:14px;}
    .note-review{background:#fff;border:1px solid #d9e5e9;border-radius:10px;padding:16px 18px;margin:8px 0;}
    .note-review-title{font-size:11px;font-weight:750;letter-spacing:1px;text-transform:uppercase;color:#48776e;margin-bottom:11px;}
    .review-chips{display:flex;flex-wrap:wrap;gap:7px;}
    .review-chip{background:#eaf5ef;color:#32674e;border:1px solid #d1e8d9;border-radius:6px;padding:7px 10px;font-size:13px;}
    .review-chip small{display:block;color:#5c7a6c;font-size:10px;margin-top:3px;}
    .unknown-fragment{white-space:pre-wrap;overflow-wrap:anywhere;border-left:3px solid #d4a767;background:#fff7e9;color:#7f633b;padding:9px 12px;margin-top:7px;font-size:13px;}
    .input-steps{display:flex;gap:10px;flex-wrap:wrap;color:#69808b;font-size:11px;margin:0 0 14px;}
    .input-steps span{background:#ecf2f4;border:1px solid #dde7eb;padding:5px 9px;border-radius:5px;}
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------------------
# 2️⃣  Данные: живой движок через api/store.py (или сервер C по HTTP)
#     Data: the live engine via api/store.py (or C's server over HTTP)
# --------------------------------------------------------------
# Язык интерфейса: английский — как термины в данных; переводчик страницы переводит его лучше всего.
# UI language: English, like the data terms; page translators handle it best.
UI_LANG = "en"


def L(code):
    """Человеческое название кода. / Display name of a code."""
    return backend.label(code, UI_LANG)


SOURCE_TEXT = {"exam": "Exam", "patient": "Patient", "pharmacy": "Pharmacy",
               "lab": "Lab", "ehr": "Health record", "family": "Family"}
OUTCOME_TEXT = {"no_effect": "No effect", "improved": "Improved", "partial": "Partial effect"}
VERDICT_TEXT = {"supported": "Supported", "doubtful": "Doubtful", "rejected": "Rejected",
                "unknown": "Not in knowledge base"}
ADD_BUTTON_TEXT = {"pharmacy": "Add pharmacy records", "lab": "Add lab results",
                   "exam": "Add exam results", "ehr": "Add health record"}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def source_text(source):
    return SOURCE_TEXT.get(source, (source or "unknown").capitalize())


def date_text(iso):
    """"2026-11-10" → "10 Nov 2026"."""
    y, m, d = str(iso).split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def stop_with(message):
    st.error(message)
    st.stop()


try:
    CASES = backend.list_cases()
except backend.BackendError as exc:
    stop_with(f"Server is not reachable: {exc}")
if not CASES:
    stop_with("No cases found in cases/.")
CASE_BY_ID = {c["id"]: c for c in CASES}


def case_title(case_id):
    c = CASE_BY_ID[case_id]
    p = c.get("patient") or {}
    sex = {"F": "female", "M": "male"}.get(p.get("sex"), p.get("sex", ""))
    number = list(CASE_BY_ID).index(case_id) + 1
    return f"{number:02} · {L(c.get('anchor_diagnosis'))} · {sex}, {p.get('age', '?')}"


# --------------------------------------------------------------
# 3️⃣  Шапка, выбор пациента, кнопки / Header, case selector, buttons
# --------------------------------------------------------------
st.markdown(
    "<div class='brand'><span class='brand-mark' aria-hidden='true'></span>"
    "<span class='brand-name'>Dr. House</span>"
    "<span class='brand-detail'>BEYOND THE FIRST DIAGNOSIS</span></div>",
    unsafe_allow_html=True,
)

input_mode = st.radio("Input mode", ["Demo cases", "Doctor's note"], horizontal=True,
                      label_visibility="collapsed", key="input_mode")

col_title, col_case = st.columns([2.6, 1.4])
with col_title:
    st.markdown("<div class='title'>Every symptom has a reason.</div>", unsafe_allow_html=True)
    st.caption("Connect the dots. Challenge the first hypothesis. Follow the evidence.")
with col_case:
    if input_mode == "Demo cases":
        case_id = st.selectbox("Select case", list(CASE_BY_ID), format_func=case_title,
                               key="case_selector")
    else:
        case_id = "doctor_note"
        st.caption("Custom input · Review extracted findings before opening the board")

# Every action (add / reset) and every patient switch bumps the number.
# The number is part of the board container key, so React rebuilds the board
# instead of patching old text nodes (which is why the Score figure got stuck).
def _bump_render():
    st.session_state["render_seq"] = st.session_state.get("render_seq", 0) + 1


if st.session_state.get("last_case_id") != case_id:
    st.session_state["last_case_id"] = case_id
    _bump_render()

def on_add(cid, ids):
    """Обработчик кнопки: выполняется ДО перерисовки, поэтому экран сразу актуален.
    Button callback: runs BEFORE the rerun, so the screen is up to date at once.
    """
    _bump_render()
    try:
        backend.add_finding(cid, ids)
    except backend.BackendError as exc:
        st.session_state.backend_error = str(exc)


def on_reset(cid):
    _bump_render()
    try:
        backend.reset(cid)
    except backend.BackendError as exc:
        st.session_state.backend_error = str(exc)


if input_mode == "Doctor's note":
    sample = {"text": "", "symptom_onset": date.today().isoformat()}
    st.markdown("<div class='input-steps'><span>01 · Describe</span><span>02 · Review findings</span><span>03 · Open board</span></div>", unsafe_allow_html=True)
    st.caption("Review the extracted findings before opening the board. Unrecognised text will be listed separately.")
    with st.form("doctor_note_form"):
        note = st.text_area("Describe the patient", value=sample["text"], height=125,
                            placeholder="Describe symptoms, examination and relevant history...", key="doctor_note_text")
        onset = st.date_input("Symptom onset", value=date.fromisoformat(sample["symptom_onset"]), key="doctor_note_onset")
        submitted = st.form_submit_button("Review findings")
    signature = (note, onset.isoformat())
    if submitted:
        st.session_state.pop("doctor_note_result", None)
        st.session_state.pop("doctor_note_review", None)
        if not note.strip():
            st.error("Enter a patient description first.")
        else:
            try:
                # Дата начала симптомов нужна для лекарств: «2 days before the symptoms».
                # The onset date is needed for medications: "2 days before the symptoms".
                parsed = backend.parse_text(note, onset.isoformat())
                st.session_state["doctor_note_review"] = {"signature": signature, "parsed": parsed}
            except backend.BackendError as exc:
                st.error(str(exc))
    review = st.session_state.get("doctor_note_review")
    if not review:
        st.caption("Review the note to see recognised findings here.")
        st.stop()
    if tuple(review["signature"]) != signature:
        st.warning("The note or onset date has changed. Review findings again to update the board.")
        st.stop()
    parsed = review["parsed"]
    findings_from_note = parsed.get("findings", [])
    if parsed.get("preview_note"):
        st.caption(parsed["preview_note"])
    chips = ""
    for item in findings_from_note:
        name = L(item["code"])
        if item.get("present") is False:
            name = f"No {name[:1].lower()}{name[1:]}"  # признака нет / sign is absent
        elif item.get("normal"):
            name += " (normal)"
        if "value" in item:
            name += f" · {item['value']} {item.get('unit', '')}".rstrip()
        source = source_text(item.get("source"))
        chips += f"<span class='review-chip'>{escape(name)}<small>{escape(source)}</small></span>"
    st.markdown(f"<div class='note-review'><div class='note-review-title'>Recognised findings · {len(findings_from_note)}</div><div class='review-chips'>{chips or 'No findings recognised.'}</div></div>", unsafe_allow_html=True)
    # Лекарства и воздействия с датой начала. / Medications and exposures with a start date.
    records_from_note = parsed.get("medications", []) + parsed.get("exposures", [])
    if records_from_note:
        med_chips = "".join(
            f"<span class='review-chip'>{escape(L(r['name']))} · since {escape(date_text(r['start']))}"
            f"<small>{escape(source_text(r.get('source')))}</small></span>" for r in records_from_note)
        st.markdown(f"<div class='note-review'><div class='note-review-title'>Medications and exposures · "
                    f"{len(records_from_note)}</div><div class='review-chips'>{med_chips}</div></div>",
                    unsafe_allow_html=True)
    # Предполагаемый диагноз врачей и прошлое лечение. / Suspected diagnosis and past treatment.
    context_chips = ""
    if parsed.get("anchor_diagnosis"):
        context_chips += (f"<span class='review-chip'>{escape(L(parsed['anchor_diagnosis']))}"
                          "<small>Initial diagnosis</small></span>")
    for t in parsed.get("treatments", []):
        outcome = OUTCOME_TEXT.get(t["outcome"], t["outcome"])
        context_chips += (f"<span class='review-chip'>{escape(L(t['name']))} · {escape(outcome)}"
                          f"<small>Treatment for {escape(L(t['for']))}</small></span>")
    if context_chips:
        st.markdown("<div class='note-review'><div class='note-review-title'>Initial diagnosis and "
                    f"treatment so far</div><div class='review-chips'>{context_chips}</div></div>",
                    unsafe_allow_html=True)
    unknown = parsed.get("unknown", [])
    if unknown:
        st.warning("Unrecognised fragments are excluded from the board. Review them before continuing.")
        for fragment in unknown:
            st.markdown(f"<div class='unknown-fragment'>{escape(str(fragment))}</div>", unsafe_allow_html=True)
    if not findings_from_note:
        st.stop()
    if st.button("Open hypothesis board", key="open_custom_board"):
        custom_case = {"id": "doctor_note", "symptom_onset": onset.isoformat(),
                       "findings": findings_from_note, "patient": parsed.get("patient", {}),
                       "anchor_diagnosis": parsed.get("anchor_diagnosis"),
                       "medications": parsed.get("medications", []),
                       "exposures": parsed.get("exposures", []),
                       "treatments": parsed.get("treatments", []), "hidden_findings": []}
        st.session_state.pop("doctor_note_result", None)
        try:
            st.session_state["doctor_note_result"] = backend.diagnose_custom(custom_case, parsed.get("hypotheses"))
        except backend.BackendError as exc:
            st.error(str(exc))
    data = st.session_state.get("doctor_note_result")
    if not data:
        st.stop()
    st.caption("Board based on the reviewed findings above. Unrecognised fragments were not included.")
else:
    if st.session_state.get("backend_error"):
        st.error(st.session_state.pop("backend_error"))

    try:
        data = backend.board(case_id)
    except backend.BackendError as exc:
        stop_with(str(exc))

    # Скрытые данные группируются по источнику: одна кнопка на источник.
    # Hidden data is grouped by source: one button per source.
    groups = {}
    for item in data["case"]["hidden_available"]:
        groups.setdefault(item.get("source") or "other", []).append(item["id"])

    button_cols = st.columns(len(groups) + 1)
    for i, (source, ids) in enumerate(groups.items()):
        with button_cols[i]:
            text = ADD_BUTTON_TEXT.get(source, f"Add data: {source_text(source)}")
            st.button(text, key="add" if i == 0 else f"add-{source}", on_click=on_add,
                      args=(case_id, ids))
    with button_cols[-1]:
        st.button("Reset", key="reset", on_click=on_reset, args=(case_id,))

case = data["case"]
result = data["result"]
revealed = set(case.get("revealed", []))

# After Reset the engine may still return previous_scores from the last run;
# in the initial state the "before/after" block must not be shown, because it
# reads as a stuck score. The engine's scores and ranking are untouched.
previous = data.get("previous_scores", {}) if revealed else {}

# Compare display positions using supplied scores; never alter the engine ranking.
# Сравниваем места для отображения; порядок и баллы движка не меняем.
previous_ranks = {name: position for position, (name, _) in enumerate(
    sorted(previous.items(), key=lambda item: item[1], reverse=True), start=1)}

# id → объект (находка / лекарство / воздействие) для подписей.
# id → object (finding / medication / exposure) for labels.
BY_ID = {}
for section in ("findings", "medications", "exposures"):
    for item in case.get(section, []):
        BY_ID[item.get("id", item.get("name"))] = item


def item_label(item_id):
    item = BY_ID.get(item_id)
    if item is None:
        return str(item_id)
    text = L(item.get("code") or item.get("name"))
    if item.get("present") is False:
        # Признак проверен и его нет. / The sign was checked and is absent.
        return f"No {text[:1].lower()}{text[1:]}"
    if item.get("normal"):
        text += " (normal)"
    if "value" in item:
        text += f" · {item['value']} {item.get('unit', '')}".rstrip()
    return text


def evidence_html(text):
    """Format known codes and dates; escape every text fragment.
    Форматируем известные коды и даты, экранируем весь входной текст.
    """
    codes = {item.get("code") or item.get("name") for item in BY_ID.values()}
    codes.update(h["disease"] for h in result.get("hypotheses", []))
    codes.update(SOURCE_TEXT)
    codes.discard(None)
    tokens = sorted(codes, key=len, reverse=True)
    pattern = r"(?<![\w])(?:\d{4}-\d{2}-\d{2}"
    if tokens:
        pattern += "|" + "|".join(re.escape(code) for code in tokens)
    pattern += r")(?![\w])"
    pieces, start = [], 0
    for match in re.finditer(pattern, str(text)):
        pieces.append(escape(str(text)[start:match.start()]))
        token = match.group()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", token):
            try:
                displayed_date = date_text(token)
                pieces.append(f"<time class='evidence-date' datetime='{escape(token)}'>{escape(displayed_date)}</time>")
            except (ValueError, IndexError):
                pieces.append(escape(token))
        else:
            pieces.append(f"<mark class='evidence-code' title='{escape(token)}'>{escape(L(token))}</mark>")
        start = match.end()
    pieces.append(escape(str(text)[start:]))
    return "".join(pieces)

# The container key changes with every state → React rebuilds the board instead of
# patching text in place; otherwise a page translator keeps showing stale numbers.
# The hash of the scores is part of the key too: any change of percentages rebuilds
# the board, even when no extra data was revealed.
scores_sig = sha256("|".join(
    f"{h.get('disease')}:{round(h.get('score', 0) * 100)}"
    for h in result.get("hypotheses", [])
).encode("utf-8")).hexdigest()[:10]

board_key = "-".join([
    "board",
    case_id,
    str(st.session_state.get("render_seq", 0)),
    scores_sig,
    *sorted(revealed),
])
if input_mode == "Doctor's note":
    board_key += "-" + sha256(repr(signature).encode("utf-8")).hexdigest()[:12]

with st.container(key=board_key):
        # ----------  Фаза / Phase ---------------------------------------
    if revealed:
        added = ", ".join(sorted({source_text(BY_ID[i].get("source")) for i in revealed if i in BY_ID}))
        st.markdown(
            "<div class='phase after'><b>02 / New data linked</b>"
            "<span class='phase-separator'>|</span>"
            f"<span>New data ({escape(added)}) completes the history. "
            "Compare the hypothesis ranking and the new evidence.</span></div>",
            unsafe_allow_html=True,
        )
    else:
        hint = ("Treatment did not help. Which hypothesis explains all the symptoms?"
                if case.get("treatments") else "Which hypothesis explains all the symptoms?")
        st.markdown(
            "<div class='phase'><b>01 / Initial workup</b>"
            f"<span class='phase-separator'>|</span><span>{escape(hint)}</span></div>",
            unsafe_allow_html=True,
        )
    st.markdown("---")

    col_left, col_center, col_right = st.columns([1.3, 1.7, 1.3])

    # ==================== Левая колонка – карта пациента ====================
    with col_left:
        st.markdown("<div class='section'><span class='section-number'>01</span>Patient</div>",
                    unsafe_allow_html=True)
        patient = case.get("patient") or {}
        sex = {"F": "Female", "M": "Male"}.get(patient.get("sex"), escape(str(patient.get("sex", ""))))
        age = patient.get("age")
        patient_heading = ", ".join(part for part in [sex, f"{age} years" if age is not None else ""] if part)
        st.markdown(
            f"""
            <div class='card patient-card'>
                <div class='patient-avatar'>{escape(str(patient.get('age', '?')))}</div>
                <div>
                    <div class='patient-title'>{escape(patient_heading) or 'Custom patient'}</div>
                    <div class='patient-id'>Synthetic patient · {escape(case['id'])}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        def row(item_id, item):
            new = " new" if item_id in revealed else ""
            badge = "<span class='new-label'>NEW</span>" if new else ""
            return (f"<div class='finding{new}'><span class='finding-label'>{escape(item_label(item_id))}</span>"
                    f"<span class='finding-meta'>{badge}<span class='source'>{escape(source_text(item.get('source')))}</span></span></div>")

        st.markdown("<div class='subheading'>Symptoms and history</div>", unsafe_allow_html=True)
        st.markdown("".join(row(f["id"], f) for f in case.get("findings", [])), unsafe_allow_html=True)

        records = case.get("medications", []) + case.get("exposures", [])
        if records:
            st.markdown("<div class='subheading'>Medications and exposures</div>", unsafe_allow_html=True)
            st.markdown("".join(row(r.get("id", r["name"]), r) for r in records),
                        unsafe_allow_html=True)

        if case.get("treatments"):
            st.markdown("<div class='subheading'>Treatment so far</div>", unsafe_allow_html=True)
            for t in case["treatments"]:
                outcome = OUTCOME_TEXT.get(t.get("outcome"), t.get("outcome", ""))
                st.markdown(
                    f"<div class='treatment'>{escape(L(t['name']))} "
                    f"<span>· {escape(L(t.get('for')))} · {escape(outcome)}</span></div>",
                    unsafe_allow_html=True,
                )

        st.markdown("<div class='subheading'>Timeline</div>", unsafe_allow_html=True)
        events = [(case["symptom_onset"], "Symptom onset", "")]
        events += [(r["start"], f"{L(r['name'])} · {source_text(r.get('source'))}",
                    " pharmacy" if r.get("id") in revealed else "") for r in records]
        events.sort(key=lambda e: e[0])
        st.markdown(
            "<div class='timeline'>" + "".join(
                f"<div class='timeline-event{cls}'><span class='timeline-date'>{date_text(d)}</span>"
                f"<span>{escape(text)}</span></div>" for d, text, cls in events) + "</div>",
            unsafe_allow_html=True,
        )

    # ==================== Центральная колонка – доска гипотез ====================
    with col_center:
        st.markdown("<div class='section'><span class='section-number'>02</span>Hypothesis board</div>",
                    unsafe_allow_html=True)

        anchor = result.get("anchor")
        if anchor:
            verdict = anchor["verdict"]
            problems = [item_label(i) for i in anchor.get("unexplained", [])]
            against = [item_label(i) for i in anchor.get("contradicts", [])]
            extra = ""
            if against:
                extra += f"<div class='anchor-unexplained'>Contradicted by: {escape(', '.join(against))}</div>"
            if anchor.get("treatment_failed"):
                extra += "<div class='anchor-unexplained'>Treatment had no effect</div>"
            st.markdown(
                f"""
                <div class='anchor card {verdict}'>
                    <div class='anchor-top'>
                        <span class='anchor-caption'>Initial diagnosis</span>
                        <span class='anchor-status'>{VERDICT_TEXT.get(verdict, verdict)}</span>
                    </div>
                    <div class='anchor-name'>{escape(L(anchor["disease"]))}</div>
                    <div class='anchor-unexplained'>Does not explain: {escape(', '.join(problems)) or '—'}</div>
                    {extra}
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown(
            "<div class='legend'>"
            "<span><i style='background:#408660'></i>Explains</span>"
            "<span><i style='background:#bc725b'></i>Contradicts</span>"
            "<span><i style='background:#94a4ad'></i>Not explained</span>"
            "<span>Hypothesis score (%)</span>"
            "</div>",
            unsafe_allow_html=True,
        )

        if not result["hypotheses"]:
            st.markdown("<div class='card'>No hypothesis from the knowledge base could be scored.</div>",
                        unsafe_allow_html=True)

        def hypo_card(idx, hypo):
            chips = "".join(f"<span class='chip explains'>✓ {escape(item_label(i))}</span>"
                            for i in hypo["explains"])
            chips += "".join(f"<span class='chip contradicts'>× {escape(item_label(i))}</span>"
                             for i in hypo["contradicts"])
            chips += "".join(f"<span class='chip unexplained'>· {escape(item_label(i))}</span>"
                             for i in hypo["unexplained"])
            badge = ("<span class='badge missing'>Cause not found</span>"
                     if hypo.get("missing_exposure") else "")
            score_pct = round(hypo["score"] * 100)
            prev = previous.get(hypo["disease"])
            prev_html = (f"<div class='previous-score'><span>Before new data: <strong>{round(prev * 100)} %</strong></span>"
                         "<span>Compared with initial workup</span></div>" if prev is not None else "")
            old_rank = previous_ranks.get(hypo["disease"])
            movement = ""
            if old_rank is not None:
                direction = "up" if old_rank > idx else "down" if old_rank < idx else "same"
                arrow = "↑" if direction == "up" else "↓" if direction == "down" else "↔"
                movement = (f"<span class='rank-change {direction}' title='Position before new data → position now'>"
                            f"{arrow} Rank {old_rank:02} → {idx:02}</span>")
            kicker = "<div class='hypo-kicker'>Leading hypothesis</div>" if idx == 1 else ""
            animation = " animate" if prev is not None and prev != hypo["score"] else ""
            initial_width = round(prev * 100) if prev is not None else score_pct
            st.markdown(
                f"""
                <div class='hypo card {"rank-1" if idx == 1 else ""}'>
                    <div class='hypo-heading'>
                        <div class='hypo-name'>{kicker}<b>{idx:02}. {escape(L(hypo["disease"]))}</b><div class='hypo-badges'>{movement}{badge}</div></div>
                        <div><div class='score'>{score_pct}<small>%</small></div><div class='score-caption'>SCORE</div></div>
                    </div>
                    <div class='symptom-chips'>{chips}</div>
                    <div class='score-track' role='progressbar' aria-label='Hypothesis score' aria-valuemin='0' aria-valuemax='100' aria-valuenow='{score_pct}'>
                        <div class='score-fill{animation}' style='width:{score_pct}%;--previous-width:{initial_width}%;--current-width:{score_pct}%'></div>
                    </div>
                    {prev_html}
                </div>
                """,
                unsafe_allow_html=True,
            )

        # На доске — топ-4, остальные под раскрывашкой. / Top-4 on the board, the rest collapsed.
        TOP_N = 4
        for idx, hypo in enumerate(result["hypotheses"][:TOP_N], start=1):
            hypo_card(idx, hypo)
        rest = result["hypotheses"][TOP_N:]
        if rest:
            with st.expander(f"More hypotheses ({len(rest)})"):
                for idx, hypo in enumerate(rest, start=TOP_N + 1):
                    hypo_card(idx, hypo)

        unscored = result.get("unscored", [])
        from_llm = [u for u in unscored if u.get("source") == "llm"]
        other = [u for u in unscored if u.get("source") != "llm"]
        if from_llm:
            # Болезни вне справочника от LLM: без баллов, только для кругозора врача.
            # Out-of-KB diseases from the LLM: no scores, only to widen the doctor's view.
            items = "".join(
                f"<li><b>{escape(u.get('label') or L(u['disease']))}</b> — "
                f"{escape(u['reason'].split(': ', 1)[-1].split(';')[0])}</li>" for u in from_llm)
            st.markdown("<div class='unscored'>LLM also suggests (not in the knowledge base, "
                        f"not scored by the engine):<ul>{items}</ul></div>",
                        unsafe_allow_html=True)
        if other:
            names = ", ".join(L(u["disease"]) for u in other)
            st.markdown(f"<div class='unscored'>Suggested, but not in the knowledge base: {escape(names)}</div>",
                        unsafe_allow_html=True)

    # ==================== Правая колонка – цепочка доказательств ====================
    with col_right:
        st.markdown("<div class='section'><span class='section-number'>03</span>Evidence chain</div>",
                    unsafe_allow_html=True)

        if data.get("explanation_text"):
            st.markdown(f"<div class='card explanation'>{escape(data['explanation_text'])}</div>",
                        unsafe_allow_html=True)

        if result["hypotheses"]:
            best = result["hypotheses"][0]
            st.markdown(
                "".join(f"<div class='evidence-step'><span class='step-number'>{n}</span>"
                        f"<span>{evidence_html(text)}</span></div>"
                        for n, text in enumerate(best["evidence_chain"], start=1)),
                unsafe_allow_html=True,
            )

        for cf in result.get("conflicts", []):
            st.markdown(
                f"<div class='card conflict'><b>Conflicting data</b><br>{evidence_html(cf['note'])}"
                f"<br><span class='reason'>{evidence_html(cf['effect'])}</span></div>",
                unsafe_allow_html=True,
            )

        nxt = result.get("next_best_test")
        if nxt:
            title = (L("medication_records") if nxt["kind"] == "records"
                     else f"Check: {L(nxt['code'])}")
            st.markdown(
                f"<div class='card next-step'><b>What to check next</b><br>{escape(title)}"
                f"<br><span class='reason'>{evidence_html(nxt.get('reason', ''))}</span></div>",
                unsafe_allow_html=True,
            )

        warnings = data.get("warnings", {})
        unknown = warnings.get("unknown_codes", []) + warnings.get("unknown_exposures", [])
        if unknown:
            st.markdown(f"<div class='unscored'>Unknown codes (not in the knowledge base): "
                        f"{escape(', '.join(unknown))}</div>", unsafe_allow_html=True)

source_note = ("engine (direct)" if backend.MODE == "direct" else f"server {backend.API_URL}")
st.markdown(
    f"<div class='footer'><span>Clinical decision support · not a medical device · "
    f"synthetic data</span><span>Data source: {escape(source_note)}</span></div>",
    unsafe_allow_html=True,
)