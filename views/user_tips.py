"""Safety tips page: warning signs, what to do, and how Safeguard reads a message."""

import streamlit as st

from views.ui import hero, icon, inject_css, topbar

SIGNS = [
    ("clock", "It rushes you", "“Akaun disekat”, “within 24 hours”, “last chance”"),
    ("link", "It wants you to click or scan", "A link or QR code to verify, pay or claim"),
    ("key", "It asks for secret codes", "TAC, OTP, PIN or password. Real banks never ask"),
    ("gift", "It sounds too good", "Big returns, easy part-time jobs, a prize or bantuan you never applied for"),
    ("coin", "It wants a small fee first", "Parcel clearance, processing fee or deposit"),
    ("phone", "It comes from a “new number”", "“Hi mak, ni nombor baru” from someone claiming to be family"),
]

STEPS = [
    ("ban", "Stop", "Don't reply, click links or scan QR codes in the message."),
    ("call", "Verify", "Call the bank, courier or agency using the number on its official website or card."),
    ("search", "Check", "Look up the phone or account number on Semak Mule (semakmule.rmp.gov.my)."),
    ("flag", "Report", "Report the message to MCMC from your result page in Safeguard."),
]

CSS = """
<style>
.tp-h { font-size: 1.15rem; font-weight: 800; color: var(--sg-ink); margin: 1.4rem 0 .2rem; }
.tp-sub { color: var(--sg-muted); font-size: .9rem; margin-bottom: .9rem; }
.tp-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: .9rem; }
.tp-sign { background: #fff; border: 1px solid var(--sg-border); border-radius: 18px;
  padding: 1.1rem 1.2rem; box-shadow: var(--sg-shadow); display: flex; gap: .9rem; }
.tp-ic { flex: none; width: 46px; height: 46px; border-radius: 14px; display: flex;
  align-items: center; justify-content: center; background: #FDECEC; color: #C0262D; }
.tp-sign b { display: block; color: var(--sg-ink); font-size: .98rem; margin-bottom: .2rem; }
.tp-sign span { color: #4A4060; font-size: .88rem; line-height: 1.45; }
.tp-steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: .9rem; }
.tp-step { position: relative; background: #fff; border: 1px solid var(--sg-border);
  border-radius: 18px; padding: 1.1rem 1.1rem 1.2rem; box-shadow: var(--sg-shadow); }
.tp-step .tp-ic { background: var(--sg-soft); color: var(--sg-violet-dk); margin-bottom: .7rem; }
.tp-num { position: absolute; top: .9rem; right: 1rem; font-size: 1.6rem; font-weight: 800;
  color: #E9E2F8; }
.tp-step b { display: block; color: var(--sg-ink); font-size: 1rem; margin-bottom: .25rem; }
.tp-step span { color: #4A4060; font-size: .88rem; line-height: 1.45; }
.tp-997 { margin-top: .9rem; display: flex; align-items: center; gap: 1.2rem; border-radius: 18px;
  padding: 1.1rem 1.4rem; color: #fff; background: linear-gradient(120deg, #8E1B22, #C0262D); }
.tp-997 .big { font-size: 2.4rem; font-weight: 800; line-height: 1; letter-spacing: .02em; }
.tp-997 p { margin: 0; color: #FDE7E8; font-size: .95rem; }
.tp-997 b { color: #fff; }
.tp-bands { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: .9rem; }
.tp-band { border-radius: 18px; padding: 1rem 1.2rem; border: 1px solid; }
.tp-band .pct { font-size: 1.5rem; font-weight: 800; }
.tp-band b { display: block; margin: .15rem 0 .3rem; }
.tp-band span { font-size: .88rem; color: #3A3150; line-height: 1.45; }
.tp-note { margin-top: .9rem; background: #fff; border: 1px dashed #D5CBEA; border-radius: 14px;
  padding: .8rem 1rem; font-size: .88rem; color: #4A4060; }
</style>
"""


def show_user_tips(user, on_logout):
    inject_css()
    topbar("Safety tips", user["display_name"], user["email"])
    hero("Staying safe from message scams",
         "What scam messages in Malaysia usually look like, and what to do if you get one.")
    st.markdown(CSS, unsafe_allow_html=True)

    signs = "".join(f'<div class="tp-sign"><div class="tp-ic">{icon(i, 24)}</div>'
                    f'<div><b>{t}</b><span>{d}</span></div></div>' for i, t, d in SIGNS)
    st.markdown(f'<div class="tp-h">Six warning signs</div>'
                f'<div class="tp-sub">One of these is enough reason to slow down.</div>'
                f'<div class="tp-grid">{signs}</div>', unsafe_allow_html=True)

    steps = "".join(f'<div class="tp-step"><div class="tp-num">{n}</div>'
                    f'<div class="tp-ic">{icon(i, 24)}</div><b>{t}</b><span>{d}</span></div>'
                    for n, (i, t, d) in enumerate(STEPS, 1))
    st.markdown(f'<div class="tp-h">Got a suspicious message? Do this</div>'
                f'<div class="tp-sub">Four steps, in this order.</div>'
                f'<div class="tp-steps">{steps}</div>'
                f'<div class="tp-997"><div class="big">997</div><p><b>Already sent money?</b> '
                f'Call the National Scam Response Centre at 997 straight away. The sooner you '
                f'call, the better the chance of freezing the transfer.</p></div>',
                unsafe_allow_html=True)

    bands = [("#FDF1F2", "#F3C7CA", "#C0262D", "50% or more", "Likely a scam",
              "Many words match scam messages. Don't act on it."),
             ("#FEF7EC", "#F6D9A8", "#B45309", "10% to 50%", "Be careful",
              "Some scam signals. Verify with the sender through an official channel first."),
             ("#EEF9F1", "#BFE6CB", "#15803D", "Below 10%", "Looks normal",
              "No scam pattern found. Still think twice before opening unexpected links.")]
    cards = "".join(f'<div class="tp-band" style="background:{bg};border-color:{bd}">'
                    f'<div class="pct" style="color:{c}">{pct}</div><b style="color:{c}">{name}'
                    f'</b><span>{text}</span></div>' for bg, bd, c, pct, name, text in bands)
    st.markdown(f'<div class="tp-h">How to read your Safeguard result</div>'
                f'<div class="tp-sub">Safeguard learned from thousands of scam and normal '
                f'messages in English and Malay, and estimates how likely your message is to '
                f'be a scam.</div><div class="tp-bands">{cards}</div>'
                f'<div class="tp-note">Safeguard knows bank, parcel, government, telco and '
                f'“new number” scams best. It is weaker on job and investment scams, and it '
                f'can\'t read images or QR codes. A “Looks normal” result is never a '
                f'guarantee.</div>', unsafe_allow_html=True)
