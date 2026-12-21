"""Step 19: report and image generation for Safeguard.

* user_result_pdf      - a user's report of one scan (PDF)
* admin_summary_pdf    - an administrator's report of users' results (PDF)
* history_log_image    - the admin history log drawn as a PNG or JPEG image

The bytes returned here are both offered as a download and saved in the
`reports` table, so every generated report is kept inside the database.
"""

from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
import textwrap
import unicodedata

from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont

MYT = timezone(timedelta(hours=8), "MYT")   # Malaysia time (no tzdata needed on Windows)

# Fonts that can show Malay/English text. Windows first, then Linux, then built-in.
FONT_CANDIDATES = [
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf",
     "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
]


def _font_files():
    for regular, bold in FONT_CANDIDATES:
        if Path(regular).exists():
            return regular, (bold if Path(bold).exists() else regular)
    return None, None


_REGULAR, _BOLD = _font_files()
_CMAP = None
if _REGULAR:
    try:
        from fontTools.ttLib import TTFont
        _CMAP = set(TTFont(_REGULAR, fontNumber=0).getBestCmap())
    except Exception:
        _CMAP = None


def clean_text(text):
    """Replace characters the report font cannot draw (mostly emojis)."""
    out = []
    for ch in str(text or ""):
        if ch in "\r":
            continue
        if ch in "\n\t":
            out.append(" " if ch == "\t" else ch)
            continue
        cat = unicodedata.category(ch)
        if cat in ("Mn", "Cf") and ord(ch) > 0x2000:      # variation selectors, ZWJ
            continue
        ok = (ord(ch) in _CMAP) if _CMAP is not None else (ord(ch) < 256)
        out.append(ch if ok else ("[emoji]" if cat == "So" or ord(ch) > 0xFFFF else "?"))
    text = "".join(out)
    while "[emoji][emoji]" in text:
        text = text.replace("[emoji][emoji]", "[emoji]")
    return text


def _myt_datetime(value):
    if value is None:
        return None
    try:
        if isinstance(value, datetime):
            dt = value
        else:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(MYT)
    except ValueError:
        return None


def to_myt(value):
    """Database timestamps (UTC) -> 'YYYY-MM-DD HH:MM MYT'."""
    if value is None or value == "":
        return "-"
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(MYT).strftime("%Y-%m-%d %H:%M MYT")


def now_myt():
    return datetime.now(MYT).strftime("%Y-%m-%d %H:%M MYT")


# Display bands (Step 19G). The model's own label is unchanged (spam if p >= 0.5);
# a "ham" message with spam probability >= UNCERTAIN_FROM is shown as "Uncertain".
UNCERTAIN_FROM = 0.10


def risk_band(prediction, spam_p):
    if prediction == "spam":
        return "suspicious"
    if spam_p is not None and spam_p >= UNCERTAIN_FROM:
        return "uncertain"
    return "legitimate"


BAND_LABEL = {"suspicious": "Likely a scam", "uncertain": "Be careful", "legitimate": "Looks normal"}
BAND_RGB = {"suspicious": (192, 38, 45), "uncertain": (217, 119, 6), "legitimate": (21, 128, 61)}
BANDS = ("suspicious", "uncertain", "legitimate")

# Placeholders created by contact normalization, shown in plain words in the analysis.
TOKEN_NAMES = {"url": "[a link]", "phone": "[a phone number]", "email": "[an e-mail address]"}


def analyse_rows(rows):
    """Summary numbers behind the charts in the admin report and the Reports page."""
    from collections import Counter
    bands = [row_band(r) for r in rows]
    counts = Counter(bands)
    per_day = {}
    hours = Counter()
    for r, b in zip(rows, bands):
        when = _myt_datetime(r.get("analyzed_at"))
        if when is None:
            continue
        per_day.setdefault(when.date(), Counter())[b] += 1
        hours[when.hour] += 1
    buckets = [0] * 10
    for r in rows:
        p = spam_probability(r)
        if p is not None:
            buckets[min(int(p * 10), 9)] += 1
    words = Counter()
    flagged = [r for r, b in zip(rows, bands) if b == "suspicious"]
    for r in flagged:
        tokens = set((r.get("normalized_text") or "").lower().split())
        for t in tokens:
            t = t.strip("<>")
            if len(t) > 2 or t in TOKEN_NAMES:
                words[TOKEN_NAMES.get(t, t)] += 1
    users = Counter(r.get("user_email") or "(no account)" for r in rows)
    return {"total": len(rows), "counts": counts, "per_day": dict(sorted(per_day.items())),
            "hours": hours, "buckets": buckets, "top_words": sorted(words.items(), key=lambda kv: (-kv[1], kv[0]))[:10],
            "n_flagged": len(flagged), "users": users}


def key_findings(a):
    """A few plain-language sentences describing the analysis."""
    total = a["total"]
    if not total:
        return []
    c = a["counts"]
    out = [f"{c['suspicious']} of {total} checked messages ({c['suspicious'] / total:.0%}) were "
           f"marked \"Likely a scam\", {c['uncertain']} \"Be careful\" and "
           f"{c['legitimate']} \"Looks normal\"."]
    if a["per_day"]:
        day, cnt = max(a["per_day"].items(), key=lambda kv: sum(kv[1].values()))
        out.append(f"The busiest day was {day:%d %b %Y} with {sum(cnt.values())} checks.")
    if a["top_words"] and a["n_flagged"]:
        word, n = a["top_words"][0]
        out.append(f"The most common feature of scam-flagged messages was {word}, found in "
                   f"{n} of {a['n_flagged']} of them ({n / a['n_flagged']:.0%}).")
    high = sum(a["buckets"][9:])
    if high:
        out.append(f"{high} message{'' if high == 1 else 's'} had a scam probability of 90% or more, which means the "
                   f"model was very confident about them.")
    return out


def row_band(row):
    return risk_band(row.get("prediction"), spam_probability(row))


def verdict_text(prediction, spam_p=None):
    band = risk_band(prediction, spam_p)
    return {"suspicious": "SUSPICIOUS (likely scam)",
            "uncertain": "UNCERTAIN - be careful (some scam signals)",
            "legitimate": "LEGITIMATE (no clear scam pattern)"}[band]


def spam_probability(row):
    """analyses.model_probability is the predicted class's probability."""
    p = row.get("model_probability")
    if p is None:
        return None
    return float(p) if row.get("prediction") == "spam" else 1 - float(p)


# ---------------------------------------------------------------------------
# PDF helpers
# ---------------------------------------------------------------------------

class _ReportPDF(FPDF):
    title_text = "Safeguard report"

    def header(self):
        self.set_font(self.family_name, "B", 9)
        self.set_text_color(90, 90, 90)
        self.cell(0, 6, clean_text("Safeguard - Malaysian Message Scam Detection (UiTM FYP prototype)"),
                  new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(200, 200, 200)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(3)
        self.set_text_color(0, 0, 0)

    def footer(self):
        self.set_y(-14)
        self.set_font(self.family_name, "", 8)
        self.set_text_color(110, 110, 110)
        self.cell(0, 6, clean_text(f"Generated {now_myt()}  |  Page {self.page_no()}/{{nb}}  |  "
                                   "Model estimate only - not a guarantee of safety."),
                  align="C")


def _new_pdf(title):
    pdf = _ReportPDF(format="A4")
    if _REGULAR:
        pdf.add_font("Body", "", _REGULAR)
        pdf.add_font("Body", "B", _BOLD)
        pdf.family_name = "Body"
    else:
        pdf.family_name = "Helvetica"
    pdf.set_title(title)
    pdf.set_author("Safeguard")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(True, margin=18)
    pdf.add_page()
    pdf.set_font(pdf.family_name, "B", 16)
    pdf.multi_cell(0, 8, clean_text(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    return pdf


def _heading(pdf, text):
    pdf.ln(3)
    pdf.set_font(pdf.family_name, "B", 12)
    pdf.cell(0, 7, clean_text(text), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(pdf.family_name, "", 10)


def _para(pdf, text, size=10):
    pdf.set_font(pdf.family_name, "", size)
    pdf.multi_cell(0, 5.5, clean_text(text), align="L", new_x="LMARGIN", new_y="NEXT")


def _kv(pdf, rows):
    for key, value in rows:
        pdf.set_font(pdf.family_name, "B", 10)
        pdf.cell(48, 6.5, clean_text(key))
        pdf.set_font(pdf.family_name, "", 10)
        pdf.multi_cell(0, 6.5, clean_text(value), align="L", new_x="LMARGIN", new_y="NEXT")


def _table(pdf, headers, rows, widths, font_size=8.5):
    pdf.set_font(pdf.family_name, "", font_size)
    from fpdf.fonts import FontFace
    heading = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=(43, 24, 80))
    with pdf.table(col_widths=widths, text_align="LEFT", line_height=4.6 * font_size / 8.5,
                   headings_style=heading, first_row_as_headings=True,
                   width=sum(widths)) as table:
        head = table.row()
        for h in headers:
            head.cell(clean_text(h))
        for r in rows:
            row = table.row()
            for v in r:
                row.cell(clean_text(v))


def _chart_box(pdf, title, height):
    """Start a chart: page break if needed, print the title, return the top y."""
    if pdf.get_y() + height + 12 > pdf.h - 20:
        pdf.add_page()
    pdf.set_font(pdf.family_name, "B", 10)
    pdf.cell(0, 6, clean_text(title), new_x="LMARGIN", new_y="NEXT")
    return pdf.get_y() + 1


def _hbars(pdf, title, items, value_fmt=lambda v, t: f"{v} ({v / t:.0%})" if t else str(v)):
    """Horizontal bars. items: [(label, value, (r, g, b))]."""
    if not items:
        return
    top = _chart_box(pdf, title, 7 * len(items))
    x0, label_w, bar_w = pdf.l_margin, 48, 100
    total = sum(v for _, v, _ in items)
    biggest = max(v for _, v, _ in items) or 1
    pdf.set_font(pdf.family_name, "", 8.5)
    for i, (label, value, rgb) in enumerate(items):
        y = top + i * 7
        pdf.set_xy(x0, y)
        pdf.cell(label_w, 5, clean_text(label)[:34])
        pdf.set_fill_color(240, 237, 248)
        pdf.rect(x0 + label_w, y + .8, bar_w, 3.6, style="F")
        pdf.set_fill_color(*rgb)
        pdf.rect(x0 + label_w, y + .8, max(bar_w * value / biggest, .6), 3.6, style="F")
        pdf.set_xy(x0 + label_w + bar_w + 3, y)
        pdf.cell(30, 5, value_fmt(value, total))
    pdf.set_y(top + 7 * len(items) + 3)


def _columns(pdf, title, labels, stacks, height=42, note=""):
    """Vertical (stacked) columns. stacks: one list per column of (value, rgb)."""
    if not labels:
        return
    top = _chart_box(pdf, title, height + 14)
    x0, width = pdf.l_margin + 8, pdf.w - pdf.l_margin - pdf.r_margin - 8
    biggest = max(sum(v for v, _ in st) for st in stacks) or 1
    step = width / len(labels)
    bar = min(step * .65, 14)
    base = top + height
    pdf.set_draw_color(220, 214, 235)
    pdf.line(x0, base, x0 + width, base)
    pdf.set_font(pdf.family_name, "", 7)
    pdf.set_text_color(110, 100, 130)
    pdf.set_xy(pdf.l_margin, top - 1)
    pdf.cell(8, 4, str(biggest))
    pdf.set_xy(pdf.l_margin, base - 3)
    pdf.cell(8, 4, "0")
    for i, (label, stack) in enumerate(zip(labels, stacks)):
        x = x0 + i * step + (step - bar) / 2
        y = base
        for value, rgb in stack:
            h = height * value / biggest
            if h > 0:
                pdf.set_fill_color(*rgb)
                pdf.rect(x, y - h, bar, h, style="F")
                y -= h
        total = sum(v for v, _ in stack)
        if total:
            pdf.set_xy(x - 2, y - 4.5)
            pdf.set_text_color(30, 16, 53)
            pdf.cell(bar + 4, 4, str(total), align="C")
            pdf.set_text_color(110, 100, 130)
        if len(labels) <= 16 or i % max(1, len(labels) // 12) == 0:
            pdf.set_xy(x0 + i * step, base + 1)
            pdf.cell(step, 4, clean_text(label), align="C")
    pdf.set_text_color(0, 0, 0)
    pdf.set_y(base + 7)
    if note:
        _para(pdf, note, size=8)


def _legend(pdf):
    pdf.set_font(pdf.family_name, "", 8)
    x = pdf.l_margin
    y = pdf.get_y()
    for b in BANDS:
        pdf.set_fill_color(*BAND_RGB[b])
        pdf.rect(x, y + 1.2, 3, 3, style="F")
        pdf.set_xy(x + 4, y)
        pdf.cell(30, 5, BAND_LABEL[b])
        x += 34
    pdf.ln(7)


def _analysis_section(pdf, rows):
    a = analyse_rows(rows)
    _heading(pdf, "Key findings")
    for line in key_findings(a):
        _para(pdf, "- " + line)
    _heading(pdf, "Data analysis")
    _hbars(pdf, "1. Results of all checked messages",
           [(BAND_LABEL[b], a["counts"].get(b, 0), BAND_RGB[b]) for b in BANDS])
    days = list(a["per_day"].items())[-31:]
    if days:
        _columns(pdf, "2. Messages checked per day",
                 [f"{d:%d/%m}" for d, _ in days],
                 [[(c.get(b, 0), BAND_RGB[b]) for b in BANDS] for _, c in days])
        _legend(pdf)
    if a["total"]:
        colours = [BAND_RGB["legitimate"]] + [BAND_RGB["uncertain"]] * 4 + [BAND_RGB["suspicious"]] * 5
        _columns(pdf, "3. How sure the model was (scam probability)",
                 [f"{i * 10}-{i * 10 + 10}%" for i in range(10)],
                 [[(n, c)] for n, c in zip(a["buckets"], colours)],
                 note="Bars on the right are messages the model was very sure were scams; bars on "
                      "the left are messages it was sure were normal. Bars in the middle are the "
                      "unclear cases.")
    if a["top_words"]:
        _hbars(pdf, f"4. Most common words in scam-flagged messages (out of {a['n_flagged']})",
               [(w, n, (124, 58, 237)) for w, n in a["top_words"]],
               value_fmt=lambda v, t: f"{v} message" + ("" if v == 1 else "s"))
        _para(pdf, "Words are shown after processing (stemmed), so 'sahkan' may appear as 'sah'.",
              size=8)
    pdf.set_fill_color(255, 255, 255)
    pdf.set_draw_color(0, 0, 0)


def _bytes(pdf):
    return bytes(pdf.output())


# ---------------------------------------------------------------------------
# 1. User report of one scan
# ---------------------------------------------------------------------------

def user_result_pdf(user, analysis, top_terms=None):
    """user: dict(email, display_name); analysis: a row from the analyses table."""
    pdf = _new_pdf("Message Scan Report")
    spam_p = spam_probability(analysis)
    _kv(pdf, [
        ("Prepared for", f"{user.get('display_name', '')} ({user.get('email', '')})"),
        ("Scan record ID", f"#{analysis['id']}"),
        ("Scanned at", to_myt(analysis.get("analyzed_at"))),
        ("Model", analysis.get("model_version", "")),
    ])
    _heading(pdf, "Result")
    pdf.set_font(pdf.family_name, "B", 13)
    band = risk_band(analysis["prediction"], spam_p)
    pdf.set_text_color(*{"suspicious": (185, 28, 28), "uncertain": (180, 83, 9),
                         "legitimate": (21, 128, 61)}[band])
    pdf.cell(0, 8, clean_text(verdict_text(analysis["prediction"], spam_p)),
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    if spam_p is not None:
        _para(pdf, f"Model spam probability: {spam_p:.1%}")
    if band == "uncertain":
        _para(pdf, f"Model C's estimate is below its 50% decision threshold, but {spam_p:.0%} "
                   "is high enough to be cautious. The message may be a scam type the model was "
                   "not trained on (for example job or investment offers). Verify the sender "
                   "through an official channel before replying, scanning QR codes, clicking "
                   "links or sending money. Scams can be reported to the NSRC hotline 997.")
    elif analysis["prediction"] == "spam":
        _para(pdf, "Advice: do not click links, share OTPs or passwords, or send money until you "
                   "verify the sender through an official channel (e.g. the bank's number on its "
                   "card or website). You can report scams to the NSRC hotline 997 or Semak Mule "
                   "(semakmule.rmp.gov.my).")
    else:
        _para(pdf, "Advice: Model C did not find typical scam patterns, but stay careful with "
                   "unexpected links, payment requests or requests for personal details.")

    _heading(pdf, "Submitted message")
    _para(pdf, analysis.get("message_text", ""))

    if top_terms:
        _heading(pdf, "Words that influenced the verdict")
        rows = [(t, "Scam" if w > 0 else "Legitimate", f"{abs(w):.3f}") for t, w in top_terms[:10]]
        _table(pdf, ["Processed word", "Pushes toward", "Weight"], rows, (70, 60, 40))

    if analysis.get("normalized_text"):
        _heading(pdf, "Text after preprocessing")
        _para(pdf, analysis["normalized_text"], size=9)

    _heading(pdf, "About this result")
    _para(pdf, "Safeguard uses a TF-IDF + Multinomial Naive Bayes model (Model C) trained on "
               "English and Malay messages. The probability is the model's estimate, not a "
               "guaranteed risk level. Safeguard is an awareness tool and a final-year project "
               "prototype; it cannot prove that a message is safe or a scam.", size=9)
    return _bytes(pdf)


# ---------------------------------------------------------------------------
# 2. Administrator report of users' results
# ---------------------------------------------------------------------------

def admin_summary_pdf(rows, admin_name, filters_text, include_messages=True):
    pdf = _new_pdf("Administrator Report - Users' Scan Results")
    total = len(rows)
    spam = sum(1 for r in rows if r["prediction"] == "spam")
    users = {r.get("user_email") or "(no account)" for r in rows}
    _kv(pdf, [
        ("Prepared by", f"Administrator: {admin_name}"),
        ("Filters", filters_text),
        ("Scans included", str(total)),
        ("Likely a scam", f"{spam} ({spam / total:.1%})" if total else "0"),
        ("Be careful", f"{sum(row_band(r) == 'uncertain' for r in rows)} "
                       f"(scam probability {UNCERTAIN_FROM:.0%}-50%)"),
        ("Looks normal", str(sum(row_band(r) == "legitimate" for r in rows))),
        ("Distinct users", str(len(users))),
    ])

    if total:
        _analysis_section(pdf, rows)

        _heading(pdf, "Results per user")
        per_user = {}
        for r in rows:
            key = r.get("user_email") or "(scans made before user accounts)"
            d = per_user.setdefault(key, {"name": r.get("user_name") or "-", "n": 0, "spam": 0,
                                          "last": r.get("analyzed_at")})
            d["n"] += 1
            d["spam"] += r["prediction"] == "spam"
        table_rows = [(email, d["name"], str(d["n"]), str(d["spam"]), str(d["n"] - d["spam"]),
                       to_myt(d["last"])) for email, d in sorted(per_user.items())]
        _table(pdf, ["User email", "Name", "Scans", "Likely a scam", "Other", "Latest scan"],
               table_rows, (52, 30, 16, 22, 22, 38))

        _heading(pdf, "Scan log")
        if include_messages:
            log_rows = []
            for r in rows:
                p = spam_probability(r)
                msg = (r.get("message_text") or "").replace("\n", " ")
                log_rows.append((f"#{r['id']}", to_myt(r.get("analyzed_at")),
                                 r.get("user_email") or "-",
                                 BAND_LABEL[row_band(r)],
                                 f"{p:.1%}" if p is not None else "-",
                                 msg[:400] + ("..." if len(msg) > 400 else "")))
            _table(pdf, ["ID", "Time", "User", "Verdict", "Spam p", "Message"], log_rows,
                   (11, 26, 34, 19, 14, 76), font_size=7.5)
        else:
            log_rows = [(f"#{r['id']}", to_myt(r.get("analyzed_at")), r.get("user_email") or "-",
                         BAND_LABEL[row_band(r)],
                         f"{spam_probability(r):.1%}" if r.get("model_probability") is not None else "-")
                        for r in rows]
            _table(pdf, ["ID", "Time", "User", "Verdict", "Spam probability"], log_rows,
                   (15, 40, 65, 30, 30))
            _para(pdf, "Message text was excluded from this report.", size=9)
    else:
        _para(pdf, "No scans match the selected filters.")

    _heading(pdf, "Notes")
    _para(pdf, "Times are Malaysia time (UTC+8). Spam probability is the Naive Bayes model's "
               "estimate. Messages may contain personal information: keep this report "
               "confidential and administrator-only.", size=9)
    return _bytes(pdf)


# ---------------------------------------------------------------------------
# 3. History log as an image (PNG / JPEG)
# ---------------------------------------------------------------------------

def _pil_font(size, bold=False):
    path = _BOLD if bold else _REGULAR
    if path:
        return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def _wrap(draw, text, font, width):
    words, lines, line = clean_text(text).replace("\n", " ").split(" "), [], ""
    for word in words:
        trial = (line + " " + word).strip()
        if draw.textlength(trial, font=font) <= width:
            line = trial
            continue
        if line:
            lines.append(line)
        while draw.textlength(word, font=font) > width:     # very long word / URL
            cut = max(1, int(len(word) * width / max(draw.textlength(word, font=font), 1)) - 1)
            lines.append(word[:cut])
            word = word[cut:]
        line = word
    if line:
        lines.append(line)
    return lines or [""]


def history_log_image(rows, image_format="PNG", title="Safeguard - User History Log",
                      max_message_lines=6):
    """Draw the history-log table (users and their message inputs) as an image."""
    image_format = "JPEG" if image_format.upper() in ("JPG", "JPEG") else "PNG"
    font, bold = _pil_font(15), _pil_font(15, bold=True)
    title_font, small = _pil_font(24, bold=True), _pil_font(13)
    cols = [("ID", 70), ("Time (MYT)", 170), ("User", 250), ("Verdict", 120),
            ("Spam p", 85), ("Message input", 620)]
    pad, line_h = 10, 21
    width = sum(w for _, w in cols) + 2 * 30

    scratch = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    prepared = []
    for r in rows:
        p = spam_probability(r)
        user = r.get("user_email") or "(no account)"
        cells = [f"#{r['id']}", to_myt(r.get("analyzed_at")).replace(" MYT", ""),
                 user, BAND_LABEL[row_band(r)],
                 f"{p:.1%}" if p is not None else "-", r.get("message_text") or ""]
        wrapped = []
        for (name, w), value in zip(cols, cells):
            lines = _wrap(scratch, value, font, w - 2 * pad)
            limit = max_message_lines if name == "Message input" else 3
            if len(lines) > limit:
                lines = lines[:limit]
                lines[-1] = lines[-1][:max(0, len(lines[-1]) - 3)] + "..."
            wrapped.append(lines)
        prepared.append((row_band(r), wrapped, max(len(x) for x in wrapped)))

    header_h = 40
    body_h = sum(n * line_h + 2 * pad for _, _, n in prepared) or 50
    height = 30 + 40 + 26 + 20 + header_h + body_h + 50
    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    x0, y = 30, 30
    d.text((x0, y), clean_text(title), font=title_font, fill=(17, 24, 39))
    y += 40
    spam = sum(1 for p, _, _ in prepared if p == "suspicious")
    unc = sum(1 for p, _, _ in prepared if p == "uncertain")
    d.text((x0, y), clean_text(f"Generated {now_myt()}  |  {len(rows)} records  |  "
                               f"{spam} suspicious, {unc} uncertain, "
                               f"{len(rows) - spam - unc} legitimate  |  "
                               "CONFIDENTIAL - administrator only"),
           font=small, fill=(90, 90, 90))
    y += 26 + 20

    d.rectangle([x0, y, width - 30, y + header_h], fill=(30, 58, 138))
    x = x0
    for name, w in cols:
        d.text((x + pad, y + 11), name, font=bold, fill="white")
        x += w
    y += header_h

    if not prepared:
        d.text((x0 + pad, y + 15), "No records.", font=font, fill=(0, 0, 0))
    for i, (pred, wrapped, n) in enumerate(prepared):
        h = n * line_h + 2 * pad
        fill = {"suspicious": (254, 242, 242), "uncertain": (255, 247, 230)}.get(
            pred, (255, 255, 255) if i % 2 else (248, 250, 252))
        d.rectangle([x0, y, width - 30, y + h], fill=fill)
        x = x0
        for ci, ((name, w), lines) in enumerate(zip(cols, wrapped)):
            colour = (0, 0, 0)
            if name == "Verdict":
                colour = {"suspicious": (185, 28, 28), "uncertain": (180, 83, 9)}.get(
                    pred, (21, 128, 61))
            for li, line in enumerate(lines):
                d.text((x + pad, y + pad + li * line_h), line,
                       font=bold if name == "Verdict" else font, fill=colour)
            x += w
        d.line([x0, y + h, width - 30, y + h], fill=(220, 220, 220))
        y += h
    x = x0
    for _, w in cols:                                   # column lines
        d.line([x, 30 + 40 + 46, x, y], fill=(220, 220, 220))
        x += w
    d.line([width - 30, 30 + 40 + 46, width - 30, y], fill=(220, 220, 220))
    d.text((x0, y + 15), "Safeguard UiTM FYP prototype. Spam p = Model C spam probability "
                         f"(model estimate). Uncertain = not flagged but spam p {UNCERTAIN_FROM:.0%}-50%.", font=small, fill=(110, 110, 110))

    buf = BytesIO()
    if image_format == "JPEG":
        img.save(buf, format="JPEG", quality=92)
    else:
        img.save(buf, format="PNG", optimize=True)
    return buf.getvalue(), ("image/jpeg" if image_format == "JPEG" else "image/png")
