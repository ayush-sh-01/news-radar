import feedparser, requests, json, os, time, random, hashlib, urllib.parse
from pathlib import Path

TOKEN = os.environ.get("TG_TOKEN", "").strip()
CHAT = os.environ.get("TG_CHAT", "").strip()
DRY_RUN = os.environ.get("DRY_RUN") == "1"                    # 1 = message nahi bhejega, sirf seen.json bharega
WINDOW = os.environ.get("WINDOW", "2h")                       # kitni purani news tak dekhna hai (2h, 6h, 1d)
MAX_PER_RUN = int(os.environ.get("MAX_PER_RUN", "25"))        # ek run mein max messages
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


def send(text):
    for _ in range(3):
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                data={"chat_id": CHAT, "text": text},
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


def main():
    if not DRY_RUN and (not TOKEN or not CHAT or "YAHAN" in TOKEN):
        print("ERROR: TG_TOKEN / TG_CHAT sahi set nahi hain.")
        return

    seen_list = load_seen()
    seen = set(seen_list)
    titles = set()
    count = 0

    pairs = [(b, k) for b, ks in KEYWORDS.items() for k in ks]
    random.shuffle(pairs)

    for bucket, kw in pairs:
        if not DRY_RUN and count >= MAX_PER_RUN:
            break
        try:
            entries = feedparser.parse(feed_url(kw)).entries[:3]
        except Exception:
            continue
        for e in entries:
            key = h(e.link)
            if key in seen:
                continue
            t = e.title.rsplit(" - ", 1)[0].lower()[:60]
            if t in titles:  # same headline, dusre outlet se
                seen.add(key)
                seen_list.append(key)
                continue
            if not DRY_RUN:
                if count >= MAX_PER_RUN:
                    break
                if not send(f"🔔 [{bucket}] {kw}\n{e.title}\n{e.link}"):
                    continue
                time.sleep(1.1)  # Telegram rate limit se bachne ke liye
            seen.add(key)
            seen_list.append(key)
            titles.add(t)
            count += 1
        time.sleep(0.5)  # Google News ko spam na lage

    SEEN_FILE.write_text(json.dumps(seen_list[-10000:]))
    print(f"{count} items {'marked (dry run)' if DRY_RUN else 'sent'}")


if __name__ == "__main__":
    main()