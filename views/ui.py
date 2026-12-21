"""Shared look-and-feel for Safeguard (Step 23: FindTag-style layout in purple).

Palette
  ink        #1E1035  sidebar, headings
  ink-2/3    #2B1850 / #4C2A8C  gradients
  violet     #8B5CF6  accent (FindTag's teal)
  violet-dk  #7C3AED  buttons, links
  soft       #F1EAFE  tinted icon tiles
  bg         #F6F4FB  page
  border     #E6E0F2
Verdict colours stay red / amber / green so "scam" always means red.
Type: Plus Jakarta Sans, served from ./static/fonts (config.toml).
"""

import html

import streamlit as st

from reports import UNCERTAIN_FROM

BAND_STYLE = {
    "suspicious": {"color": "#C0262D", "tint": "#FDECEC", "tag": "Likely a scam",
                   "title": "This message looks like a scam"},
    "uncertain": {"color": "#B45309", "tint": "#FEF3E2", "tag": "Be careful",
                  "title": "Not sure: treat this message with care"},
    "legitimate": {"color": "#15803D", "tint": "#E7F7EC", "tag": "Looks normal",
                   "title": "No clear scam pattern found"},
}

ADVICE = {
    "suspicious": [
        "Do not click any link or scan any QR code in the message.",
        "Never share your TAC, OTP, PIN or banking password. Banks never ask for them.",
        "Do not transfer money, even if the message sounds urgent or official.",
        "Lost money already? Call the National Scam Response Centre at 997 right away.",
    ],
    "uncertain": [
        "Contact the sender through an official number or website you find yourself, "
        "not the one in the message.",
        "Be extra careful with job offers, investment returns and prize claims. These scam "
        "types are not well covered by the model yet.",
        "Do not pay any fee or deposit before you have verified the offer.",
    ],
    "legitimate": [
        "The model did not find the patterns it knows from scam messages.",
        "Still think twice before opening unexpected links or sending money.",
    ],
}

# Small line icons (24x24, stroke = currentColor)
ICONS = {
    "shield": '<path d="M12 3l7 3v5c0 4.6-3 8.3-7 10-4-1.7-7-5.4-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
    "alert": '<path d="M12 4l9 16H3z"/><path d="M12 10v4"/><path d="M12 17.5v.5"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7"/><path d="M12 17v.5"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l3 3 5-6"/>',
    "inbox": '<path d="M4 13l2-8h12l2 8v6H4z"/><path d="M4 13h5l1 2h4l1-2h5"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7"/><path d="M18 14c2 .6 3 2.8 3 6"/>',
    "chart": '<path d="M4 20V4"/><path d="M4 20h16"/><path d="M8 16l4-5 3 3 5-6"/>',
    "message": '<path d="M4 5h16v11H9l-5 4z"/>',
    "lock": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    "flag": '<path d="M5 21V4"/><path d="M5 4h11l-2 4 2 4H5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "key": '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9"/><path d="M16 7l3 3"/>',
    "gift": '<rect x="4" y="9" width="16" height="11" rx="1"/><path d="M3 9h18"/><path d="M12 9v11"/><path d="M12 9c-2-4-6-4-6-1.5S9 9 12 9c3 0 6-.5 6-2.5S14 5 12 9z"/>',
    "coin": '<circle cx="12" cy="12" r="9"/><path d="M14.5 9.5c-.5-1-1.5-1.5-2.5-1.5-1.5 0-2.5.8-2.5 2s1 1.6 2.5 2 2.5.8 2.5 2-1 2-2.5 2c-1.1 0-2-.5-2.5-1.5"/><path d="M12 6.5V8"/><path d="M12 16v1.5"/>',
    "phone": '<rect x="7" y="3" width="10" height="18" rx="2"/><path d="M11 18h2"/>',
    "ban": '<circle cx="12" cy="12" r="9"/><path d="M6 6l12 12"/>',
    "search": '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>',
    "call": '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a1 1 0 0 1-1 1A16 16 0 0 1 4 5a1 1 0 0 1 1-1z"/>',
}


def icon(name, size=22):
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" '
            f'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')


CSS = """
<style>
:root {
  --sg-ink: #1E1035; --sg-ink-2: #2B1850; --sg-ink-3: #4C2A8C;
  --sg-violet: #8B5CF6; --sg-violet-dk: #7C3AED; --sg-soft: #F1EAFE;
  --sg-bg: #F6F4FB; --sg-card: #FFFFFF; --sg-border: #E6E0F2;
  --sg-text: #1B1230; --sg-muted: #6B6383;
  --sg-shadow: 0 1px 2px rgba(30,16,53,.04), 0 8px 24px rgba(30,16,53,.06);
  --sg-shadow-lg: 0 20px 50px rgba(30,16,53,.16);
}
.block-container { max-width: 1180px; padding-top: 3.4rem; padding-bottom: 3rem; }
[data-testid="stHeader"] { background: transparent; }
h1, h2, h3, h4 { color: var(--sg-ink); letter-spacing: -.02em; }
.stMarkdown h4 { font-size: 1.15rem; font-weight: 700; }
.stMarkdown h3 { font-size: 1.4rem; }
:focus-visible { outline: 3px solid rgba(124,58,237,.45) !important; outline-offset: 2px; }

/* ---------- sidebar (FindTag shell) ---------- */
section[data-testid="stSidebar"] > div:first-child {
  background: radial-gradient(circle at 0% 0%, rgba(139,92,246,.28), transparent 45%), #1E1035;
}
[data-testid="stSidebarNav"] a, [data-testid="stSidebarNavLink"] {
  border-radius: 12px; padding: .55rem .8rem; margin: 2px 0; color: #D8CFF0 !important;
  font-weight: 500; position: relative;
}
[data-testid="stSidebarNavLink"]:hover { background: rgba(255,255,255,.07) !important; }
[data-testid="stSidebarNavLink"][aria-current="page"] {
  background: linear-gradient(90deg, rgba(139,92,246,.32), rgba(139,92,246,.08)) !important;
  color: #FFFFFF !important;
}
[data-testid="stSidebarNavLink"][aria-current="page"]::before {
  content: ''; position: absolute; left: -.9rem; top: 22%; bottom: 22%; width: 4px;
  border-radius: 0 4px 4px 0; background: #A78BFA;
}
[data-testid="stSidebarNavLink"] span { color: inherit !important; }
[data-testid="stSidebarNavLink"][aria-current="page"] [data-testid="stIconMaterial"] { color: #C4B5FD !important; }
[data-testid="stSidebarLogo"], [data-testid="stLogo"] { height: 2.6rem !important; max-width: 13.5rem !important; }
.sg-tip { background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.09);
  border-radius: 16px; padding: .9rem 1rem; color: #D8CFF0; font-size: .82rem; line-height: 1.45; }
.sg-tip b { color: #FFFFFF; display: block; margin-bottom: .2rem; font-size: .88rem; }
.sg-tip svg { color: #C4B5FD; margin-bottom: .35rem; }
section[data-testid="stSidebar"] .stButton > button {
  background: transparent; border: 1px solid rgba(255,255,255,.14); color: #D8CFF0;
}
section[data-testid="stSidebar"] .stButton > button:hover {
  background: rgba(255,255,255,.08); color: #FFFFFF; border-color: rgba(255,255,255,.3);
}

/* ---------- top bar ---------- */
.sg-topbar { display: flex; align-items: center; justify-content: space-between; gap: 1rem;
  padding-bottom: 1rem; margin-bottom: 1.2rem; border-bottom: 1px solid var(--sg-border); }
.sg-topbar h1 { font-size: 1.45rem; margin: 0; padding: 0; font-weight: 700; }
.sg-chip { display: flex; align-items: center; gap: .65rem; background: #fff;
  border: 1px solid var(--sg-border); border-radius: 14px; padding: .3rem .8rem .3rem .3rem; }
.sg-avatar { width: 36px; height: 36px; border-radius: 10px; display: inline-flex;
  align-items: center; justify-content: center; color: #fff; font-weight: 700; font-size: .85rem;
  background: linear-gradient(135deg, var(--sg-violet), var(--sg-ink-3)); }
.sg-chip-name { display: block; font-weight: 600; font-size: .86rem; line-height: 1.15; color: var(--sg-ink); }
.sg-chip-role { display: block; font-size: .72rem; color: var(--sg-muted); }

/* ---------- hero banner ---------- */
.sg-hero { position: relative; overflow: hidden; border-radius: 22px; padding: 1.9rem 2rem;
  color: #fff; box-shadow: var(--sg-shadow-lg); margin-bottom: 1.1rem;
  background: linear-gradient(120deg, #1E1035 0%, #3B2172 58%, #7C3AED 135%); }
.sg-hero h2 { color: #fff; font-size: 1.6rem; margin: 0 0 .35rem; padding: 0; font-weight: 800; }
.sg-hero p { color: #DDD3F5; max-width: 600px; margin: 0; font-size: 1rem; }
.sg-hero::after { content: ''; position: absolute; right: -60px; top: -60px; width: 260px;
  height: 260px; border-radius: 50%; border: 40px solid rgba(167,139,250,.18); }
.sg-hero .sg-hero-icon { position: absolute; right: 2.6rem; bottom: 1.1rem; color: rgba(255,255,255,.13); }
.sg-pill { display: inline-flex; align-items: center; gap: .45rem; padding: .32rem .8rem;
  border-radius: 999px; background: rgba(167,139,250,.16); color: #DDD6FE; font-size: .78rem;
  font-weight: 600; border: 1px solid rgba(196,181,253,.28); margin-bottom: .8rem; }

/* ---------- stat cards ---------- */
.sg-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 1rem; margin-bottom: 1.1rem; }
.sg-stat { display: flex; align-items: center; gap: 1rem; padding: 1.1rem 1.2rem;
  background: var(--sg-card); border: 1px solid var(--sg-border); border-radius: 18px;
  box-shadow: var(--sg-shadow); }
.sg-stat-icon { width: 50px; height: 50px; border-radius: 14px; display: flex; align-items: center;
  justify-content: center; flex-shrink: 0; }
.sg-stat-icon.violet { background: var(--sg-soft); color: var(--sg-violet-dk); }
.sg-stat-icon.red { background: #FEE2E2; color: #B91C1C; }
.sg-stat-icon.amber { background: #FEF3C7; color: #B45309; }
.sg-stat-icon.green { background: #DCFCE7; color: #15803D; }
.sg-stat-icon.ink { background: #ECE7F6; color: var(--sg-ink-3); }
.sg-stat-value { font-size: 1.6rem; font-weight: 800; color: var(--sg-ink); line-height: 1; }
.sg-stat-label { font-size: .82rem; color: var(--sg-muted); margin-top: .3rem; }

/* ---------- cards ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--sg-card); border-radius: 18px !important; border-color: var(--sg-border) !important;
  box-shadow: var(--sg-shadow);
}
[data-testid="stExpander"] details { background: #FFFFFF; border-radius: 14px; border-color: var(--sg-border); }
.sg-card-head { display: flex; align-items: center; justify-content: space-between;
  margin: -.2rem 0 .6rem; }
.sg-card-head h3 { font-size: 1.05rem; margin: 0; padding: 0; font-weight: 700; }
.sg-card-head span { font-size: .82rem; color: var(--sg-muted); }
.sg-muted { color: var(--sg-muted); font-size: .9rem; }

/* ---------- inputs and buttons ---------- */
.sg-privacy { display: flex; gap: .5rem; align-items: flex-start; background: #FEF7EC;
  border: 1px solid #F6D9A8; color: #7A3E06; border-radius: 10px; padding: .55rem .75rem;
  font-size: .84rem; line-height: 1.45; margin: -.2rem 0 .6rem; }
.sg-privacy::before { content: "!"; flex: none; width: 18px; height: 18px; border-radius: 50%;
  background: #D97706; color: #fff; font-weight: 800; font-size: .72rem; display: flex;
  align-items: center; justify-content: center; margin-top: .1rem; }
[data-testid="stButtonGroup"] button[aria-checked="true"] {
  background: var(--sg-violet-dk) !important; border-color: var(--sg-violet-dk) !important;
  color: #FFFFFF !important; box-shadow: 0 4px 12px rgba(124,58,237,.28);
}
[data-testid="stButtonGroup"] button[aria-checked="true"] p { color: #FFFFFF !important; }
div[data-testid="stTextArea"] textarea, div[data-testid="stTextInput"] input {
  background: #FCFBFE; border-radius: 12px;
}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"],
div[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"] {
  font-weight: 700; box-shadow: 0 6px 16px rgba(124,58,237,.28); border: 0;
  background: linear-gradient(135deg, #8B5CF6, #6D28D9);
}
.stButton > button[kind="primary"]:hover, div[data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"]:hover {
  transform: translateY(-1px); background: linear-gradient(135deg, #7C3AED, #5B21B6);
}
.stButton > button, .stDownloadButton > button { font-weight: 600; }

/* ---------- result ---------- */
.sg-result { border-radius: 20px; padding: 1.4rem 1.5rem 1.3rem; margin: .2rem 0 .6rem;
  border: 1px solid var(--sg-border); background: #FFFFFF; box-shadow: var(--sg-shadow); }
.sg-result-title { font-size: 1.35rem; font-weight: 800; margin: .1rem 0 1rem; color: var(--sg-ink); }
.sg-bubble-row { display: flex; flex-direction: column; align-items: flex-start; gap: .35rem; }
.sg-bubble { background: #EFEAF8; color: var(--sg-ink); border-radius: 18px 18px 18px 4px;
  padding: .8rem 1rem; max-width: 92%; white-space: pre-wrap; word-break: break-word;
  font-size: .96rem; line-height: 1.5; max-height: 220px; overflow: auto; }
.sg-tag { display: inline-flex; align-items: center; gap: .4rem; font-weight: 700;
  font-size: .8rem; padding: .3rem .75rem; border-radius: 999px; color: #FFFFFF; }
.sg-meter { position: relative; height: 12px; border-radius: 999px; margin: 2.6rem 0 .35rem; display: flex; }
.sg-zone { height: 100%; }
.sg-zone:first-child { border-radius: 999px 0 0 999px; }
.sg-zone:last-child { border-radius: 0 999px 999px 0; }
.sg-marker { position: absolute; top: -9px; width: 4px; height: 30px; border-radius: 3px;
  background: var(--sg-ink); box-shadow: 0 0 0 3px #FFFFFF; transform: translateX(-2px); }
.sg-marker-label { position: absolute; top: -34px; transform: translateX(-50%);
  font-weight: 800; color: var(--sg-ink); font-size: .95rem; white-space: nowrap; }
.sg-scale { position: relative; height: 1.1rem; color: var(--sg-muted); font-size: .78rem; }
.sg-scale span { position: absolute; transform: translateX(-50%); }
.sg-scale span:first-child { transform: none; }
.sg-scale span:last-child { transform: none; right: 0; }
.sg-advice { border-radius: 14px; padding: 1rem 1.2rem; margin-top: 1rem; }
.sg-advice h4 { margin: 0 0 .4rem; font-size: 1rem; color: var(--sg-ink); padding: 0; }
.sg-advice ul { margin: 0; padding-left: 1.1rem; }
.sg-advice li { margin: .25rem 0; color: #2C2342; }

/* ---------- history list ---------- */
.sg-hist { display: flex; gap: .85rem; align-items: flex-start; }
.sg-hist-badge { display: inline-flex; align-items: center; padding: .25rem .65rem;
  border-radius: 999px; font-size: .74rem; font-weight: 700; white-space: nowrap; }
.sg-hist-text { color: #2C2342; font-size: .95rem; line-height: 1.45;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.sg-hist-meta { color: var(--sg-muted); font-size: .8rem; margin-top: .15rem; }

/* ---------- sign-in page ---------- */
.sg-auth-side { position: relative; overflow: hidden; border-radius: 24px; padding: 3rem 2.6rem;
  min-height: 560px; display: flex; flex-direction: column; justify-content: center; color: #fff;
  background: radial-gradient(circle at 80% 85%, rgba(167,139,250,.42), transparent 45%),
              linear-gradient(150deg, #1E1035, #4C2A8C); }
.sg-auth-side h2 { color: #fff; font-size: 2.2rem; font-weight: 800; line-height: 1.12; margin: 0 0 .7rem; padding: 0; }
.sg-auth-side p { color: #DDD3F5; margin: 0 0 1.4rem; }
.sg-auth-side ul { list-style: none; padding: 0; margin: 0 0 1.6rem; }
.sg-auth-side li { display: flex; gap: .6rem; align-items: center; color: #EDE9FE; margin-bottom: .7rem; }
.sg-auth-side li svg { color: #A78BFA; flex: none; }
.sg-auth-side .sg-bubble { background: rgba(255,255,255,.1); color: #F5F3FF; }
.sg-brand { display: flex; align-items: center; gap: .65rem; font-weight: 700; font-size: 1.12rem;
  color: var(--sg-ink); margin-bottom: 1rem; }
.sg-brand img { width: 38px; height: 38px; }
@media (prefers-reduced-motion: no-preference) {
  .sg-marker { animation: sg-slide .7s ease-out both; }
  @keyframes sg-slide { from { left: 0 !important; opacity: 0; } }
}
@media (max-width: 640px) {
  .sg-hero { padding: 1.4rem; } .sg-hero h2 { font-size: 1.3rem; }
  .sg-auth-side { min-height: 0; padding: 2rem 1.5rem; } .sg-auth-side h2 { font-size: 1.6rem; }
  .sg-auth-side ul, .sg-auth-side .sg-bubble-row { display: none; }
}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def esc(text):
    return html.escape("" if text is None else str(text))


def initials(name):
    parts = [p for p in str(name or "?").split() if p]
    return (parts[0][0] + (parts[1][0] if len(parts) > 1 else "")).upper() if parts else "?"


def topbar(title, name, role):
    st.markdown(f"""
<div class="sg-topbar"><h1>{esc(title)}</h1>
<div class="sg-chip"><span class="sg-avatar">{esc(initials(name))}</span>
<span><span class="sg-chip-name">{esc(name)}</span><span class="sg-chip-role">{esc(role)}</span></span>
</div></div>""", unsafe_allow_html=True)


def hero(title, text, icon_name="shield", pill=None):
    pill_html = f'<div class="sg-pill">{icon("lock", 14)} {esc(pill)}</div>' if pill else ""
    st.markdown(f"""
<div class="sg-hero">{pill_html}<h2>{esc(title)}</h2><p>{esc(text)}</p>
<span class="sg-hero-icon">{icon(icon_name, 92)}</span></div>""", unsafe_allow_html=True)


def stat_cards(items):
    """items: list of (value, label, tone, icon_name)."""
    cells = "".join(
        f'<div class="sg-stat"><div class="sg-stat-icon {tone}">{icon(ic)}</div>'
        f'<div><div class="sg-stat-value">{esc(value)}</div>'
        f'<div class="sg-stat-label">{esc(label)}</div></div></div>'
        for value, label, tone, ic in items)
    st.markdown(f'<div class="sg-stats">{cells}</div>', unsafe_allow_html=True)


def card_head(title, note=""):
    st.markdown(f'<div class="sg-card-head"><h3>{esc(title)}</h3><span>{esc(note)}</span></div>',
                unsafe_allow_html=True)


def sidebar_footer(on_logout, tip_title, tip_text, key="sidebar_logout"):
    with st.sidebar:
        st.markdown(f'<div class="sg-tip">{icon("shield", 20)}<b>{esc(tip_title)}</b>'
                    f'{esc(tip_text)}</div>', unsafe_allow_html=True)
        st.write("")
        if st.button("Log out", icon=":material/logout:", key=key, width="stretch"):
            on_logout()


def meter(spam_p):
    """Three-zone bar: legitimate / uncertain / suspicious, with a marker at the score."""
    low, high = UNCERTAIN_FROM * 100, 50
    pos = max(0.0, min(100.0, spam_p * 100))
    return f"""
<div class="sg-meter" role="img" aria-label="Scam probability {pos:.0f} percent">
  <div class="sg-zone" style="width:{low}%;background:#22A06B"></div>
  <div class="sg-zone" style="width:{high - low}%;background:#E8A33D"></div>
  <div class="sg-zone" style="width:{100 - high}%;background:#C0262D"></div>
  <div class="sg-marker" style="left:{pos}%"></div>
  <div class="sg-marker-label" style="left:{min(max(pos, 4), 96)}%">{spam_p:.0%}</div>
</div>
<div class="sg-scale"><span style="left:0">0%</span><span style="left:{low}%">{low:.0f}%</span>
<span style="left:50%">50%</span><span>100%</span></div>"""


def result_card(band, message, spam_p):
    s = BAND_STYLE[band]
    advice = "".join(f"<li>{esc(a)}</li>" for a in ADVICE[band])
    heading = {"suspicious": "What to do now", "uncertain": "Before you reply",
               "legitimate": "Good to know"}[band]
    st.markdown(f"""
<div class="sg-result" style="border-top: 6px solid {s['color']}">
  <div class="sg-result-title">{esc(s['title'])}</div>
  <div class="sg-bubble-row">
    <div class="sg-bubble">{esc(message)}</div>
    <span class="sg-tag" style="background:{s['color']}">{esc(s['tag'])}</span>
  </div>
  {meter(spam_p)}
  <div class="sg-advice" style="background:{s['tint']}">
    <h4>{heading}</h4><ul>{advice}</ul>
  </div>
</div>""", unsafe_allow_html=True)


def history_item(band, text, meta):
    s = BAND_STYLE[band]
    st.markdown(f"""
<div class="sg-hist"><span class="sg-hist-badge" style="background:{s['tint']};color:{s['color']}">{esc(s['tag'])}</span>
<div><div class="sg-hist-text">{esc(text)}</div>
<div class="sg-hist-meta">{esc(meta)}</div></div></div>""", unsafe_allow_html=True)


def account_menu(user, on_logout):
    """Kept for older imports: now shows the FindTag-style top bar only."""
    topbar("", user["display_name"], user["email"])


def verdict_breakdown(counts, title="Verdicts in the filtered log"):
    """Compact horizontal bars: one row per verdict, count and share printed beside it."""
    total = sum(counts.values()) or 1
    rows = ""
    for band in ("suspicious", "uncertain", "legitimate"):
        n = counts.get(band, 0)
        s = BAND_STYLE[band]
        rows += (f'<div style="display:grid;grid-template-columns:120px 1fr 96px;gap:.8rem;'
                 f'align-items:center;margin:.45rem 0">'
                 f'<span class="sg-hist-badge" style="background:{s["tint"]};color:{s["color"]};'
                 f'justify-self:start">{esc(s["tag"])}</span>'
                 f'<div style="background:#F1EDF8;border-radius:999px;height:12px;overflow:hidden">'
                 f'<div style="width:{n / total * 100:.1f}%;height:100%;background:{s["color"]};'
                 f'border-radius:999px"></div></div>'
                 f'<span style="font-weight:700;color:#1E1035;font-size:.92rem">{n:,}'
                 f'<span style="color:#6B6383;font-weight:500"> ({n / total:.0%})</span></span></div>')
    st.markdown(f'<div class="sg-result" style="padding:1rem 1.3rem">'
                f'<div style="font-weight:700;color:#1E1035;margin-bottom:.3rem">{esc(title)}</div>'
                f'{rows}</div>', unsafe_allow_html=True)
