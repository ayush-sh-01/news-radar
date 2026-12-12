import feedparser, requests, json, os, re, time, hashlib, html, calendar, urllib.parse
from datetime import datetime, timezone, timedelta
from pathlib import Path

# ---------- Settings (sab env variables se badal sakte ho) ----------
TOKEN = os.environ.get("TG_TOKEN", "").strip()
CHAT = os.environ.get("TG_CHAT", "").strip()
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
DRY_RUN = os.environ.get("DRY_RUN") == "1"               # 1 = sirf seen.json bharo, kuch bhejo mat
WINDOW = os.environ.get("WINDOW", "2h")                  # kitni purani news tak dekhna hai (2h, 6h, 1d)
MAX_AI = int(os.environ.get("MAX_AI", "40"))             # ek run mein AI ko max kitni headlines bhejni hain
MIN_SCORE = int(os.environ.get("MIN_SCORE", "6"))        # is score ya upar = full card
MAX_CARDS = int(os.environ.get("MAX_CARDS", "10"))       # ek run mein max full cards
MAX_PER_RUN = int(os.environ.get("MAX_PER_RUN", "25"))   # sirf fallback (bina AI) mode ke liye
# Gemini model: pehle yeh try hoga, fail hua toh neeche wale
GEMINI_MODELS = [m for m in [
    os.environ.get("GEMINI_MODEL", "").strip(),
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
] if m]
SEEN_FILE = Path("seen.json")

KEYWORDS = {
    "AI & Frontier Tech": [
        "artificial intelligence breakthrough", "generative AI", "LLM model release",
        "AI agents", "autonomous AI", "AGI artificial general intelligence",
        "OpenAI", "ChatGPT", "Google DeepMind", "Gemini AI", "Anthropic Claude",
        "Meta Llama", "xAI Grok", "Mistral AI", "Perplexity AI", "DeepSeek AI",
        "Nvidia AI", "Blackwell GPU", "AI chip war", "semiconductor India",
        "TSMC", "ASML", "AMD AI", "Intel crisis", "Qualcomm AI", "ARM Holdings",
        "AI data center", "data center India", "AI infrastructure", "nuclear power data center",
        "IndiaAI Mission", "Sovereign AI India", "Krutrim AI", "Sarvam AI",
        "AI bubble", "AI valuation", "AI job impact", "AI layoffs", "AI regulation",
        "AI safety", "humanoid robots", "Tesla Optimus", "Figure AI", "Boston Dynamics",
        "quantum computing", "Neuralink", "brain computer interface", "Apple Intelligence",
        "Microsoft Copilot", "deepfake scam", "cybersecurity breach", "cloud computing",
    ],

    "Indian Startups & Business": [
        "Indian startup", "startup funding India", "unicorn startup India",
        "startup IPO India", "startup shutdown India", "startup scandal India",
        "startup layoffs India", "founder controversy India", "venture capital India",
        "Peak XV Partners", "Accel India", "Blume Ventures", "Y Combinator India",
        "Zomato", "Eternal Zomato", "Blinkit", "Zepto", "Swiggy Instamart",
        "quick commerce India", "Flipkart", "Amazon India", "Meesho", "Nykaa",
        "Myntra", "BigBasket", "FirstCry", "Lenskart", "boAt Aman Gupta", "Mamaearth",
        "Paytm", "PhonePe", "Razorpay", "CRED", "Zerodha", "Nithin Kamath",
        "Groww", "Upstox", "Angel One", "BharatPe", "Pine Labs", "Navi Sachin Bansal",
        "PhysicsWallah", "Byju's crisis", "Unacademy", "Ola Electric", "Bhavish Aggarwal",
        "Ather Energy", "EV market India", "Oyo Ritesh Agarwal", "Delhivery",
        "Shiprocket", "Zoho Sridhar Vembu", "Freshworks", "Postman", "BrowserStack",
        "Tata Group", "Tata Motors", "Tata Electronics", "TCS", "Titan Company",
        "Air India", "IndiGo airlines", "SpiceJet crisis", "Akasa Air", "Indian aviation",
        "Reliance Industries", "Jio", "Adani Group", "Mahindra", "Infosys", "Wipro",
        "HCLTech", "ITC business", "HUL", "Maruti Suzuki", "Bajaj Auto",
        "DMart Avenue Supermarts", "Haldiram deal", "Amul business",
    ],

    "Global Business & Tech Giants": [
        "Elon Musk", "SpaceX", "Starship launch", "Starlink India", "Tesla",
        "Apple business", "Google antitrust", "Microsoft", "Amazon AWS",
        "Meta Platforms", "Netflix business model", "Uber", "Airbnb", "Spotify",
        "Samsung", "Palantir", "Databricks", "Snowflake", "Stripe",
        "business case study", "company turnaround", "corporate scandal",
        "hostile takeover", "merger acquisition", "monopoly antitrust",
        "supply chain shift", "China plus one India", "manufacturing in India",
        "Make in India electronics", "Foxconn India", "Apple manufacturing India",
    ],

    "Economy & Market Moves": [
        "RBI policy", "SEBI action", "stock market crash", "IPO listing India",
        "Warren Buffett", "Berkshire Hathaway", "BlackRock", "Goldman Sachs report",
        "Morgan Stanley India", "inflation India", "rupee dollar", "gold price surge",
        "silver price surge", "crude oil impact India", "FII DII flows",
        "US Fed interest rate", "global recession", "trade war tariffs",
        "UPI transaction record", "digital rupee CBDC", "fintech regulation India",
    ],

    "Self-Improvement & Human Behavior": [
        "human psychology study", "behavioral economics", "cognitive bias",
        "decision making psychology", "dopamine detox science", "social media addiction study",
        "attention span research", "habit formation science", "procrastination psychology",
        "imposter syndrome", "overthinking psychology", "emotional intelligence",
        "persuasion psychology", "negotiation tactics", "body language confidence",
        "communication skills", "public speaking confidence", "high performers habits",
        "founder mindset", "mental toughness", "stoicism philosophy",
        "longevity science", "sleep science productivity", "burnout recovery",
    ],

    "Creator Economy & Podcasts": [
        "YouTube algorithm update", "YouTube monetization", "creator economy India",
        "podcast India", "Nikhil Kamath podcast", "Raj Shamani", "Think School",
        "Dhruv Rathee", "Ranveer Allahbadia", "content creation AI",
        "personal branding", "storytelling framework",
    ],
}


IST = timezone(timedelta(hours=5, minutes=30))

BUCKET_EMOJI = {
    "AI & Frontier Tech": "🤖",
    "Indian Startups & Business": "🚀",
    "Global Business & Tech Giants": "🌍",
    "Economy & Market Moves": "📈",
    "Self-Improvement & Human Behavior": "🧠",
    "Creator Economy & Podcasts": "🎙️",
}

TAG_EMOJI = {
    "Tax": "🧾",
    "Stock Market": "📈",
    "Business": "🏢",
    "Startup": "🚀",
    "Economy": "💰",
    "Self-Improvement": "🧠",
    "Human Behavior": "🧩",
    "India": "🇮🇳",
    "Tech/AI": "🤖",
    "New Content/Trend": "✨",
    "Other": "📌",
}

PROMPT = """You are a research assistant for an Indian content creator. He makes (1) motivational content and (2) fact-based, source-verified, politically neutral explainers in simple Hinglish for YouTube (3.5-5 minute scripts) and Instagram reels.

Analyse every news headline in the INPUT list. Rules:
- Use ONLY what the headline says plus well-known background. Never invent numbers, quotes, names or dates. If the headline is unclear, say "headline se clear nahi" in the summary.
- Write summary, why, content_idea and hook in casual Hinglish (Roman script, simple words, short sentences).
- tags: choose 1 to 4 from exactly this list: ["Tax","Stock Market","Business","Startup","Economy","Self-Improvement","Human Behavior","India","Tech/AI","New Content/Trend","Other"].
  Add "India" when it is about India, Indian companies or Indian policy. Add "Tax" only if it is about tax, GST, ITR, duty or similar. Add "Stock Market" if it can move shares, IPOs, indices or a listed company. Add "New Content/Trend" if it is a new platform/creator/format/trend a creator could ride.
- stocks: listed companies / sectors / indices it relates to (example: "Zomato (Eternal), Nifty FMCG"), or "" if none.
- score from 1 to 10 for how useful this is for the creator: 8-10 = big, timely, India-relevant or very explainable/viral; 5-7 = decent; 1-4 = minor, repetitive, evergreen article or opinion fluff.
- summary: 1-2 short sentences, what happened. why: one line, why it matters. content_idea: one concrete idea with format (Reel or YouTube) and angle. hook: the first line he can say on camera (max 15 words).
- Stay politically neutral. No opinions on parties or politicians.

Return ONLY a JSON array (no markdown, no extra text), one object per input id, exactly in this shape:
{"id":0,"score":7,"tags":["Business","India"],"summary":"...","why":"...","stocks":"...","content_idea":"...","hook":"..."}

INPUT:
"""


def esc(s):
    return html.escape(str(s or ""), quote=False)


def feed_url(q):
    q = urllib.parse.quote(f"{q} when:{WINDOW}")
    return f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"


def h(link):
    return hashlib.md5(link.encode()).hexdigest()[:16]


def load_seen():
    try:
        return json.loads(SEEN_FILE.read_text())
    except Exception:
        return []


def pub_ts(e):
    t = e.get("published_parsed")
    return calendar.timegm(t) if t else 0


def fmt_time(ts):
    if not ts:
        return "time n/a"
    return datetime.fromtimestamp(ts, IST).strftime("%d %b, %I:%M %p")


def split_title(e):
    """Google News title = 'Headline - Source'. Dono alag karo."""
    title = e.get("title", "").strip()
    src = (e.get("source") or {}).get("title", "")
    if " - " in title:
        head, tail = title.rsplit(" - ", 1)
        return head.strip(), (src or tail.strip())
    return title, src or "News"


# ---------- Telegram ----------
def send(text):
    text = text[:4000]
    for _ in range(3):
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                data={
                    "chat_id": CHAT,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": "true",
                },
                timeout=20,
            )
        except requests.RequestException as ex:
            print("Network error:", ex)
            time.sleep(3)
            continue
        if r.status_code == 200:
            return True
        if r.status_code == 429:
            wait = r.json().get("parameters", {}).get("retry_after", 5)
            time.sleep(wait + 1)
            continue
        print("Telegram error:", r.status_code, r.text)
        return False
    return False


# ---------- Gemini (free tier): ek run = ek hi API call ----------
def clean_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    return text


def analyze(items):
    """Saari headlines ek saath Gemini ko bhejo. Fail hua toh None."""
    if not GEMINI_KEY:
        return None
    payload = [
        {"id": i, "headline": it["headline"], "source": it["source"]}
        for i, it in enumerate(items)
    ]
    prompt = PROMPT + json.dumps(payload, ensure_ascii=False)
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"},
    }
    for model in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            r = requests.post(
                url,
                headers={"x-goog-api-key": GEMINI_KEY, "Content-Type": "application/json"},
                json=body,
                timeout=120,
            )
        except requests.RequestException as ex:
            print(f"Gemini network error ({model}):", ex)
            continue
        if r.status_code != 200:
            print(f"Gemini {model} -> {r.status_code}: {r.text[:200]}")
            continue
        try:
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            data = json.loads(clean_json(text))
            result = {int(d["id"]): d for d in data if isinstance(d, dict) and "id" in d}
            if result:
                print(f"Gemini OK: {model} ({len(result)} items)")
                return result
        except Exception as ex:
            print(f"Gemini parse error ({model}):", ex)
    return None


def get_score(d):
    try:
        return int(float(d.get("score", 0)))
    except Exception:
        return 0


# ---------- Message formats ----------
def build_card(it, d):
    tags = [t for t in (d.get("tags") or []) if t in TAG_EMOJI][:4] or ["Other"]
    tag_line = "  ".join(f"{TAG_EMOJI[t]} {t}" for t in tags)
    score = get_score(d)
    fire = "🔥" if score >= 8 else "⭐"
    lines = [
        f"{fire} <b>{score}/10</b>   {esc(tag_line)}",
        "",
        f"<b>{esc(it['headline'])}</b>",
        "",
    ]
    if d.get("summary"):
        lines.append(f"📝 <b>Kya hua:</b> {esc(d['summary'])}")
    if d.get("why"):
        lines.append(f"💡 <b>Kyun zaroori:</b> {esc(d['why'])}")
    if d.get("stocks"):
        lines.append(f"📊 <b>Stocks/Sector:</b> {esc(d['stocks'])}")
    if d.get("content_idea"):
        lines.append("")
        lines.append(f"🎬 <b>Content idea:</b> {esc(d['content_idea'])}")
    if d.get("hook"):
        lines.append(f"🪝 <b>Hook:</b> {esc(d['hook'])}")
    lines.append("")
    lines.append(f"📰 {esc(it['source'])}   🕒 {fmt_time(it['ts'])}")
    lines.append(f"🔗 <a href=\"{html.escape(it['link'], quote=True)}\">Poori khabar padho</a>")
    return "\n".join(lines)


def build_plain(it):
    """Bina AI wala simple format (fallback)."""
    emoji = BUCKET_EMOJI.get(it["bucket"], "🔔")
    return (
        f"{emoji} <b>{esc(it['bucket'])}</b>  •  <i>{esc(it['kw'])}</i>\n\n"
        f"<b>{esc(it['headline'])}</b>\n\n"
        f"📰 {esc(it['source'])}   🕒 {fmt_time(it['ts'])}\n"
        f"🔗 <a href=\"{html.escape(it['link'], quote=True)}\">Poori khabar padho</a>"
    )


def build_digest_chunks(rest):
    """Kam important khabrein: ek compact list."""
    chunks, cur = [], "📋 <b>Baaki khabrein (kam important)</b>\n"
    for it in rest:
        line = (
            f"\n• {esc(it['headline'])} — <i>{esc(it['source'])}</i> "
            f"<a href=\"{html.escape(it['link'], quote=True)}\">🔗</a>"
        )
        if len(cur) + len(line) > 3800:
            chunks.append(cur)
            cur = "📋 <b>Baaki khabrein (contd.)</b>\n"
        cur += line
    if rest:
        chunks.append(cur)
    return chunks


# ---------- News collect ----------
def collect(seen, seen_list):
    """Saare keywords check karo, sirf naye aur unique items lo."""
    items, titles = [], set()
    for bucket, kws in KEYWORDS.items():
        for kw in kws:
            try:
                entries = feedparser.parse(feed_url(kw)).entries[:3]
            except Exception:
                continue
            for e in entries:
                link = e.get("link", "")
                if not link:
                    continue
                key = h(link)
                if key in seen:
                    continue
                headline, source = split_title(e)
                tkey = headline.lower()[:60]
                if tkey in titles:  # same headline, dusre outlet se
                    seen.add(key)
                    seen_list.append(key)
                    continue
                titles.add(tkey)
                items.append({
                    "key": key, "bucket": bucket, "kw": kw,
                    "headline": headline, "source": source,
                    "link": link, "ts": pub_ts(e),
                })
            time.sleep(0.3)  # Google News ko spam na lage
    return items


def main():
    if not DRY_RUN and (not TOKEN or not CHAT or "YAHAN" in TOKEN):
        print("ERROR: TG_TOKEN / TG_CHAT sahi set nahi hain.")
        return

    seen_list = load_seen()
    seen = set(seen_list)
    items = collect(seen, seen_list)
    items.sort(key=lambda x: x["ts"], reverse=True)  # sabse nayi pehle

    def mark(it):
        seen.add(it["key"])
        seen_list.append(it["key"])

    if DRY_RUN:
        for it in items:
            mark(it)
        SEEN_FILE.write_text(json.dumps(seen_list[-10000:]))
        print(f"{len(items)} items marked (dry run)")
        return

    chosen = items[:MAX_AI]
    now = datetime.now(IST).strftime("%d %b, %I:%M %p")
    sent_cards = sent_rest = 0

    analysis = analyze(chosen) if chosen else None

    if chosen and analysis is None:
        # Fallback: AI nahi chala toh simple format mein bhejo (system band nahi hoga)
        fb = chosen[:MAX_PER_RUN]
        fb.sort(key=lambda x: x["ts"])
        send(f"📡 <b>News Radar</b> • {now}\n{len(fb)} nayi khabrein (AI summary abhi off hai) 👇")
        time.sleep(1.1)
        for it in fb:
            if send(build_plain(it)):
                mark(it)
                sent_cards += 1
            time.sleep(1.1)
    elif chosen:
        important, rest = [], []
        for i, it in enumerate(chosen):
            d = analysis.get(i)
            sc = get_score(d) if d else 0
            if d and sc >= MIN_SCORE:
                important.append((sc, it, d))
            else:
                rest.append(it)
        important.sort(key=lambda x: (x[0], x[1]["ts"]), reverse=True)
        for sc, it, d in important[MAX_CARDS:]:
            rest.append(it)
        top = important[:MAX_CARDS]

        send(
            f"📡 <b>News Radar</b> • {now}\n"
            f"🔥 {len(top)} important  •  📋 {len(rest)} baaki\n"
            f"⚠️ AI sirf headline se samajhta hai — video banane se pehle source verify zaroor karo."
        )
        time.sleep(1.1)

        # Sabse important sabse neeche (chat mein last mein dikhega)
        for sc, it, d in sorted(top, key=lambda x: (x[0], x[1]["ts"])):
            if send(build_card(it, d)):
                mark(it)
                sent_cards += 1
            time.sleep(1.1)

        if rest:
            ok = True
            for c in build_digest_chunks(rest):
                ok = send(c) and ok
                time.sleep(1.1)
            if ok:
                for it in rest:
                    mark(it)
                sent_rest = len(rest)

    SEEN_FILE.write_text(json.dumps(seen_list[-10000:]))
    print(f"cards: {sent_cards}, digest: {sent_rest}, naye mile: {len(items)}")


if __name__ == "__main__":
    main()
