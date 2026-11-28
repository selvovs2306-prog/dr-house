# --------------------------------------------------------------
# app.py – Streamlit‑прототип интерфейса проекта «Dr. House»
# --------------------------------------------------------------
import json
import pathlib
from html import escape
import streamlit as st

# --------------------------------------------------------------
# 0️⃣  Настройки страницы
# --------------------------------------------------------------
st.set_page_config(
    page_title="Dr. House | Diagnostický panel",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --------------------------------------------------------------
# 1️⃣  Конфигурация и вспомогательные функции
# --------------------------------------------------------------
USE_MOCK = True                                 # позже переключим на реальный API
PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA_PATH = pathlib.Path(__file__).resolve().parent / "data"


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
    </style>
    """,
    unsafe_allow_html=True,
)


# ----------  Чтение JSON‑файлов ------------------------------------
@st.cache_data
def load_json(file_name: str):
    """Читает JSON из папки data/ (кешируется)."""
    path = DATA_PATH / file_name
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# --------------------------------------------------------------
# 2️⃣  Загрузка данных‑моков и кейсов
# --------------------------------------------------------------
# Use the team's shared patient file; do not duplicate cases/ or kb/ in ui/.
case_before = json.loads(
    (PROJECT_ROOT / "cases" / "atropine_01.json").read_text(encoding="utf-8")
)
case_after = case_before.copy()

# Diagnostic results remain UI fixtures until the server is connected.
# Мок‑данные, которые формируют доску гипотез
MOCK_BEFORE = load_json("MOCK_BEFORE.json")
MOCK_AFTER  = load_json("MOCK_AFTER.json")


# --------------------------------------------------------------
# 3️⃣  Управление состоянием (Session State)
# --------------------------------------------------------------
if "demo_state" not in st.session_state:
    st.session_state.demo_state = "before"   # before / after

def reset_demo():
    st.session_state.demo_state = "before"

def add_pharmacy_data():
    st.session_state.demo_state = "after"


# --------------------------------------------------------------
# 4️⃣  Словарь переводов кодов → словацкий текст
# --------------------------------------------------------------
LABELS = {
    "tachycardia": "Zrýchlený srdcový tep",
    "blurred_vision": "Rozmazané videnie",
    "fever": "Mierna horúčka",
    "dry_flushed_skin": "Červená suchá koža",
    "confusion": "Zmätenosť",
    "denies_new_medications": "Pacient: „Nové lieky neužívam.“",
    "mydriasis": "Rozšírené zrenice",
    "viral_infection": "Vírusová infekcia",
    "arrhythmia": "Arytmia",
    "anticholinergic_toxicity": "Anticholinergická intoxikácia",
    "atropine_eye_drops": "Atropínové očné kvapky",
}


# --------------------------------------------------------------
# 5️⃣  Основной UI
# --------------------------------------------------------------
# ----------  Получаем информацию о пациенте (fallback) ----------
patient = case_before.get("patient") or case_after.get("patient")
if patient is None:
    st.error("❗ Информация о пациенте отсутствует в обоих JSON‑файлах.")
    st.stop()

# ----------  Шапка и заголовок ---------------------------------
st.markdown(
    "<div class='brand'><span class='brand-mark' aria-hidden='true'></span>"
    "<span class='brand-name'>Dr. House</span>"
    "<span class='brand-detail'>ZA PRVOU DIAGNÓZOU</span></div>",
    unsafe_allow_html=True,
)

col_title, col_case = st.columns([2.6, 1.4])
with col_title:
    st.markdown("<div class='title'>Každý príznak má svoj dôvod.</div>", unsafe_allow_html=True)
    st.caption("Prepojte súvislosti. Preverte prvú hypotézu. Sledujte dôkazy.")
with col_case:
    st.selectbox("Vybrať prípad", ["01 · Tachykardia a poruchy videnia"], key="case_selector")

# ----------  Кнопки управления ---------------------------------
col_btn1, col_btn2 = st.columns([1, 4])
with col_btn1:
    if st.button("Pridať údaje z lekárne", key="add"):
        add_pharmacy_data()
with col_btn2:
    if st.button("Resetovať", key="reset"):
        reset_demo()

# ----------  Фаза (phase) ---------------------------------------
if st.session_state.demo_state == "after":
    st.markdown(
        "<div class='phase after'><b>02 / Údaje prepojené</b>"
        "<span class='phase-separator'>|</span>"
        "<span>Záznam z lekárne dopĺňa anamnézu. Porovnajte poradie hypotéz a nové dôkazy.</span>"
        "</div>",
        unsafe_allow_html=True,
    )
else:
    st.markdown(
        "<div class='phase'><b>01 / Základné vyšetrenie</b>"
        "<span class='phase-separator'>|</span>"
        "<span>Liečba nepomohla. Ktorá hypotéza dokáže vysvetliť všetky príznaky?</span>"
        "</div>",
        unsafe_allow_html=True,
    )
st.markdown("---")

# ----------  Три колонки ----------------------------------------
col_left, col_center, col_right = st.columns([1.3, 1.7, 1.3])

# ==================== Левая колонка – карта пациента ====================
with col_left:
    st.markdown("<div class='section'><span class='section-number'>01</span>Karta pacienta</div>", unsafe_allow_html=True)

    st.markdown(
        f"""
        <div class='card patient-card'>
            <div class='patient-avatar'>{patient['age']}</div>
            <div>
                <div class='patient-title'>{'Žena' if patient['sex'] == 'F' else 'Muž' if patient['sex'] == 'M' else escape(str(patient['sex']))}, {patient['age']} rokov</div>
                <div class='patient-id'>Modelový pacient · Prípad 01</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("<div class='subheading'>Symptómy a anamnéza</div>", unsafe_allow_html=True)

    # ----  Находим список симптомов (findings) --------------------
    findings = case_before.get("findings") or case_after.get("findings", [])
    for f in findings:
        label = LABELS.get(f["code"], f["code"])
        src   = {
            "exam": "Vyšetrenie",
            "patient": "Pacient",
            "pharmacy": "Lekáreň",
            "lab": "Laboratórium",
        }.get(f.get("source"), f.get("source", "Neznámy"))
        st.markdown(
            f"<div class='finding'><span class='finding-label'>{escape(label)}</span>"
            f"<span class='source'>{escape(src)}</span></div>",
            unsafe_allow_html=True,
        )

    # ----------  Doterajšia liečba ---------------------------
    treatments = case_before.get("treatments") or case_after.get("treatments", [])
    if treatments:
        st.markdown("<div class='subheading'>Doterajšia liečba</div>", unsafe_allow_html=True)
        for treatment in treatments:
            treatment_label = {
                "symptomatic": "Symptomatická liečba",
                "rate_control": "Kontrola srdcovej frekvencie",
            }.get(treatment["name"], treatment["name"])
            outcome = {"no_effect": "Bez účinku"}.get(treatment["outcome"], treatment["outcome"])
            st.markdown(
                f"<div class='treatment'>{escape(treatment_label)} <span>· {escape(outcome)}</span></div>",
                unsafe_allow_html=True,
            )

    # ----------  Тайм‑лайн -----------------------------------
    st.markdown("<div class='subheading'>Časová os</div>", unsafe_allow_html=True)
    if st.session_state.demo_state == "after":
        st.markdown(
            """
            <div class='timeline'>
                <div class='timeline-event pharmacy'>
                    <span class='timeline-date'>10. 11. 2026</span>
                    <span>Atropínové očné kvapky · lekáreň</span>
                </div>
                <div class='timeline-event'>
                    <span class='timeline-date'>12. 11. 2026</span>
                    <span>Začiatok príznakov</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div class='timeline'>
                <div class='timeline-event'>
                    <span class='timeline-date'>12. 11. 2026</span>
                    <span>Začiatok príznakov</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

# ==================== Центральная колонка – доска гипотез ====================
with col_center:
    st.markdown("<div class='section'><span class='section-number'>02</span>Doska hypotéz</div>", unsafe_allow_html=True)

    brain = MOCK_BEFORE if st.session_state.demo_state == "before" else MOCK_AFTER

    # ----------  Якорь (очевидный диагноз) ----------
    anchor = brain["anchor"]
    verdict = "drží sa" if anchor["verdict"] == "holds" else "odmietnutá"
    anchor_unexplained = []
    for fid in anchor.get("unexplained", []):
        code = next(
            (f["code"] for f in findings if f["id"] == fid),
            fid,
        )
        anchor_unexplained.append(LABELS.get(code, code))

    st.markdown(
        f"""
        <div class='anchor card {"rejected" if anchor["verdict"] != "holds" else ""}'>
            <div class='anchor-top'>
                <span class='anchor-caption'>Východisková diagnóza</span>
                <span class='anchor-status'>{'Pretrváva' if anchor["verdict"] == "holds" else 'Zamietnutá'}</span>
            </div>
            <div class='anchor-name'>{escape(LABELS.get(anchor["disease"], anchor["disease"]))}</div>
            <div class='anchor-unexplained'>Nevysvetľuje: {escape(', '.join(anchor_unexplained)) or '—'}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        "<div class='legend'>"
        "<span><i style='background:#408660'></i>Vysvetľuje</span>"
        "<span><i style='background:#bc725b'></i>Protirečí</span>"
        "<span><i style='background:#94a4ad'></i>Nevysvetľuje</span>"
        "<span>Skóre hypotézy (%)</span>"
        "</div>",
        unsafe_allow_html=True,
    )

    # ----------  Список гипотез ----------
    for idx, hypo in enumerate(brain["hypotheses"], start=1):
        explains    = set(hypo.get("explains", []))
        contradicts = set(hypo.get("contradicts", []))
        unexplained = set(hypo.get("unexplained", []))

        def _label(fid):
            code = next((f["code"] for f in findings if f["id"] == fid), fid)
            return LABELS.get(code, code)

        # чипсы‑индикаторы
        chips = ""
        for fid in sorted(explains):
            chips += f"<span class='chip explains'>✓ {escape(_label(fid))}</span>"
        for fid in sorted(contradicts):
            chips += f"<span class='chip contradicts'>× {escape(_label(fid))}</span>"
        for fid in sorted(unexplained):
            chips += f"<span class='chip unexplained'>· {escape(_label(fid))}</span>"

        score_pct = int(hypo["score"] * 100)
        previous_score_html = ""
        if st.session_state.demo_state == "after":
            previous_score = hypo.get("previous_score")
            if previous_score is None:
                baseline = next((h for h in MOCK_BEFORE["hypotheses"] if h["disease"] == hypo["disease"]), None)
                previous_score = baseline["score"] if baseline is not None else None
            if previous_score is not None:
                previous_score_html = f"<div class='previous-score'>Pred doplnením údajov: {round(previous_score * 100)} %</div>"

        st.markdown(
            f"""
            <div class='hypo card {"rank-1" if idx == 1 else ""}'>
                <div class='hypo-heading'>
                    <b>{idx:02}. {escape(LABELS.get(hypo["disease"], hypo["disease"]))}</b>
                    <div class='score'>{score_pct}<small>%</small></div>
                </div>
                <div class='symptom-chips'>{chips}</div>
                <div class='score-track'>
                    <div class='score-fill' style='width:{score_pct}%'></div>
                </div>
                {previous_score_html}
            </div>
            """,
            unsafe_allow_html=True,
        )

# ==================== Правая колонка – цепочка доказательств ====================
with col_right:
    st.markdown("<div class='section'><span class='section-number'>03</span>Reťazec dôkazov</div>", unsafe_allow_html=True)

    best = brain["hypotheses"][0]

    for step, txt in enumerate(best["evidence_chain"], start=1):
        st.markdown(f"{step}. {txt}")

    if brain.get("conflicts"):
        st.markdown("<b>Rozpor v údajoch</b>", unsafe_allow_html=True)
        for cf in brain["conflicts"]:
            note = cf.get("note", "")
            st.markdown(f"⚠️ {note}")

    nxt = brain.get("next_best_test")
    if nxt:
        st.markdown("<b>Čo overiť ďalej</b>", unsafe_allow_html=True)
        st.markdown(f"- **{nxt.get('label', '')}**")

# --------------------------------------------------------------
# 6️⃣  Инструкция в сайдбаре (необязательно)
# --------------------------------------------------------------
st.sidebar.info(
    """
    **Ako používať demo**

    1️⃣ Najprv vidíte „zjavný diagnóz“ – vírusová infekcia.  
    2️⃣ Kliknutím na **„Pridať údaje z lekárne“** з’являються аптечні записи, і гіпотеза **«anticholinergické otrávenie»** піднімається на 1‑те місце.  
    3️⃣ Кнопка **„Resetovať“** повертає інтерфейс у початковий стан.  

    Поточні дані беруться з локальних JSON‑файлів. Коли буде готовий сервер C, достатньо замінити `MOCK_BEFORE`/`MOCK_AFTER` на запит до API.
    """
)