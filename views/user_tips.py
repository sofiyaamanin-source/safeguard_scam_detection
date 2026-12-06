"""Step 20: plain-language safety tips and how Safeguard works."""

import streamlit as st

from views.ui import hero, inject_css, topbar


def show_user_tips(user, on_logout):
    inject_css()
    topbar("Safety tips", user["display_name"], user["email"])
    hero("Staying safe from message scams",
         "What scam messages in Malaysia usually look like, and what to do if you get one.")
    c1, c2 = st.columns(2, gap="medium")
    with c1.container(border=True, height="stretch"):
        st.markdown("#### Signs that a message may be a scam")
        st.markdown(
            "- **It rushes you.** \"Akaun disekat\", \"within 24 hours\", \"last chance\".\n"
            "- **It asks you to click a link or scan a QR code** to verify, pay or claim.\n"
            "- **It asks for your TAC, OTP, PIN or password.** Real banks never do.\n"
            "- **It offers money that seems too good:** big investment returns, a high-paying "
            "part-time job, a prize or bantuan you didn't apply for.\n"
            "- **It asks for a small fee first:** parcel clearance, processing or deposit.\n"
            "- **It comes from a new number** claiming to be family (\"Hi mak, ni nombor baru\").")

    with c2.container(border=True, height="stretch"):
        st.markdown("#### If you think it's a scam")
        st.markdown(
            "1. Don't reply, click links or scan QR codes in the message.\n"
            "2. Contact the bank, courier or agency using a number from its official website "
            "or card, not the one in the message.\n"
            "3. Check a phone or account number on Semak Mule (semakmule.rmp.gov.my).\n"
            "4. If you've already transferred money, call the National Scam Response Centre "
            "at **997** as soon as possible.")

    with st.container(border=True):
        st.markdown("#### How Safeguard works")
        st.write("Safeguard learned from thousands of real English scam and normal SMS "
                 "messages, plus Malay versions of them. It looks at the words in your "
                 "message and estimates how often similar wording appeared in scams.")
        st.markdown(
            "- **Likely a scam:** 50% chance or higher.\n"
            "- **Be careful:** between 10% and 50%. Some scam signals, so verify first.\n"
            "- **Looks normal:** below 10%.")
        st.write("It knows bank, parcel, government, telco and \"new number\" scams best. It "
                 "is weaker on job and investment scams, and it cannot read images or QR "
                 "codes. A normal result is never a guarantee.")
