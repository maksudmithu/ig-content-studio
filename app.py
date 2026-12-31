import streamlit as st
import streamlit.components.v1 as components
import requests
from bs4 import BeautifulSoup
import json
import os
import re

# Page Configuration
st.set_page_config(
    page_title="IG Advisor | Professional Content Studio",
    page_icon="🛡️",
    layout="wide"
)

# Custom Minimalist & Professional Corporate UI Styling
st.markdown("""
    <style>
    .main { background-color: #f8fafc; color: #1e293b; }
    .hero-container {
        padding: 2rem 1.5rem;
        background: #ffffff;
        border-radius: 12px;
        border: 1px solid #e2e8f0;
        margin-bottom: 1.5rem;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    .hero-title {
        font-size: 1.75rem;
        font-weight: 700;
        color: #0f172a;
        margin-bottom: 0.25rem;
    }
    .hero-subtitle {
        color: #64748b;
        font-size: 0.95rem;
    }
    .stButton>button {
        width: 100%;
        border-radius: 8px;
        font-weight: 600;
        height: 44px;
        background-color: #0f172a;
        color: white;
        border: none;
    }
    .stButton>button:hover {
        background-color: #334155;
    }
    </style>
""", unsafe_allow_html=True)

st.markdown("""
    <div class="hero-container">
        <div class="hero-title">IG Advisor Content Studio</div>
        <div class="hero-subtitle">Generate professional, human-crafted social media campaigns from official IG Insights.</div>
    </div>
""", unsafe_allow_html=True)

# Secure API Key Loading
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()
if not OPENROUTER_API_KEY:
    try:
        OPENROUTER_API_KEY = str(st.secrets.get("OPENROUTER_API_KEY", "")).strip()
    except Exception:
        OPENROUTER_API_KEY = ""

# Session state for persistent campaign output across reruns
if "campaign_result" not in st.session_state:
    st.session_state.campaign_result = None

def render_exact_copy_button(text_to_copy, button_key):
    safe_json_text = json.dumps(text_to_copy)
    safe_id = re.sub(r"[^a-zA-Z0-9_]", "_", button_key)
    html_code = f"""
    <div style="margin: 6px 0;">
        <button id="btn_{safe_id}" type="button" onclick="copyExact_{safe_id}()" style="
            background-color: #0f172a;
            color: #ffffff;
            border: none;
            border-radius: 8px;
            padding: 10px 16px;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
            width: 100%;
            height: 44px;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        ">Copy Exact Content</button>
    </div>
    <script>
        function copyExact_{safe_id}() {{
            const exactText = {safe_json_text};
            const btn = document.getElementById("btn_{safe_id}");
            const showSuccess = () => {{
                const prev = btn.innerText;
                btn.innerText = "Copied Exact Content";
                btn.style.backgroundColor = "#15803d";
                setTimeout(() => {{
                    btn.innerText = prev;
                    btn.style.backgroundColor = "#0f172a";
                }}, 1800);
            }};
            const fallback = () => {{
                try {{
                    const parentDoc = window.parent && window.parent.document ? window.parent.document : document;
                    const ta = parentDoc.createElement("textarea");
                    ta.value = exactText;
                    ta.style.position = "fixed";
                    ta.style.opacity = "0";
                    parentDoc.body.appendChild(ta);
                    ta.focus();
                    ta.select();
                    parentDoc.execCommand("copy");
                    parentDoc.body.removeChild(ta);
                    showSuccess();
                }} catch (e) {{
                    btn.innerText = "Use Raw Box Below";
                }}
            }};
            if (navigator.clipboard && window.isSecureContext) {{
                navigator.clipboard.writeText(exactText).then(showSuccess).catch(fallback);
            }} else {{
                fallback();
            }}
        }}
    </script>
    """
    components.html(html_code, height=56)

def find_clean_plain_image(soup, base_url="https://www.ig.ca"):
    blocked_keywords = [
        "logo", "brand", "icon", "sprite", "avatar", "favicon",
        "header", "footer", "badge", "button", "arrow", "ig-logo", "investors-group", "tracking"
    ]
    candidates = []

    for img in soup.find_all("img"):
        src = (img.get("src") or img.get("data-src") or "").strip()
        alt = (img.get("alt") or "").lower()
        cls = " ".join(img.get("class") or []).lower()

        if not src or src.startswith("data:") or ".svg" in src.lower():
            continue

        full_src = src if src.startswith("http") else f"{base_url}{src if src.startswith('/') else '/' + src}"
        combined = f"{full_src.lower()} {alt} {cls}"
        if any(bad in combined for bad in blocked_keywords):
            continue

        score = 0
        for kw in ["insight", "article", "editorial", "hero", "banner", "media", "content"]:
            if kw in full_src.lower():
                score += 2
        candidates.append((score, full_src))

    if candidates:
        candidates.sort(key=lambda x: x[0], reverse=True)
        return candidates[0][1]

    og_img = soup.find("meta", property="og:image")
    if og_img and og_img.get("content"):
        og_url = og_img["content"].strip()
        if not any(bad in og_url.lower() for bad in blocked_keywords):
            return og_url
    return ""

@st.cache_data(ttl=900)
def fetch_fully_dynamic_ig_data():
    base_category_links = [
        "https://www.ig.ca/en/insights/your-financial-life/tax",
        "https://www.ig.ca/en/insights/your-financial-life/business-owner",
        "https://www.ig.ca/en/insights/your-financial-life/mortgages-and-loans",
        "https://www.ig.ca/en/insights/your-financial-life/estate-planning",
        "https://www.ig.ca/en/insights/your-financial-life/investing",
        "https://www.ig.ca/en/insights/your-financial-life/value-of-advice",
        "https://www.ig.ca/en/insights/your-financial-life/retirement"
    ]
    dynamic_data = {}
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    }

    for cat_url in base_category_links:
        try:
            cat_name = cat_url.split("/")[-1].replace("-", " ").title()
            dynamic_data[cat_name] = {"url": cat_url, "articles": []}
            resp = requests.get(cat_url, headers=headers, timeout=6)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                seen = set()
                for a_tag in soup.find_all("a", href=True):
                    href = a_tag["href"]
                    title = " ".join(a_tag.get_text().split()).strip()
                    if "/insights/" in href and len(title) > 15 and title not in seen:
                        seen.add(title)
                        full_url = href if href.startswith("http") else f"https://www.ig.ca{href}"
                        dynamic_data[cat_name]["articles"].append({"title": title, "url": full_url})
        except Exception:
            continue

    fallback_data = {
        "Tax": {
            "url": "https://www.ig.ca/en/insights/your-financial-life/tax",
            "articles": [
                {"title": "Why it's better not to get a tax refund", "url": "https://www.ig.ca/en/insights/tax/why-its-better-not-to-get-a-tax-refund"},
                {"title": "Tax on rental income", "url": "https://www.ig.ca/en/insights/tax/tax-on-rental-income"},
                {"title": "Tax-Loss Selling: Opportunities when you have unrealized capital losses", "url": "https://www.ig.ca/en/insights/tax/tax-loss-selling"},
                {"title": "What is income splitting in Canada? And how can it reduce your tax?", "url": "https://www.ig.ca/en/insights/tax/what-is-income-splitting-in-canada"}
            ]
        },
        "Business Owner": {
            "url": "https://www.ig.ca/en/insights/your-financial-life/business-owner",
            "articles": [
                {"title": "Succession planning for Canadian business owners", "url": "https://www.ig.ca/en/insights/business-owner/succession-planning"},
                {"title": "Tax-efficient ways to withdraw money from your corporation", "url": "https://www.ig.ca/en/insights/business-owner/withdraw-money-corporation"}
            ]
        },
        "Mortgages And Loans": {
            "url": "https://www.ig.ca/en/insights/your-financial-life/mortgages-and-loans",
            "articles": [
                {"title": "Fixed vs. variable rate mortgages in Canada", "url": "https://www.ig.ca/en/insights/mortgages-and-loans/fixed-vs-variable"},
                {"title": "Strategies to pay off your mortgage faster", "url": "https://www.ig.ca/en/insights/mortgages-and-loans/pay-off-mortgage-faster"}
            ]
        },
        "Value Of Advice": {
            "url": "https://www.ig.ca/en/insights/your-financial-life/value-of-advice",
            "articles": [
                {"title": "How holistic financial planning builds long-term confidence", "url": "https://www.ig.ca/en/insights/value-of-advice/holistic-financial-planning"},
                {"title": "Why working with a financial advisor improves wealth outcomes", "url": "https://www.ig.ca/en/insights/value-of-advice/improves-wealth-outcomes"}
            ]
        },
        "Investing": {
            "url": "https://www.ig.ca/en/insights/your-financial-life/investing",
            "articles": [
                {"title": "What are private investments and how do they work?", "url": "https://www.ig.ca/en/insights/investing/what-are-private-investments-and-how-do-they-work"},
                {"title": "RDSP mistakes to avoid", "url": "https://www.ig.ca/en/insights/investing/rdsp-mistakes-to-avoid"},
                {"title": "Is saving for your child's education still worth it? The research says yes", "url": "https://www.ig.ca/en/insights/investing/is-saving-for-your-childs-education-still-worth-it"},
                {"title": "How long does it take stock markets to recover from a downturn?", "url": "https://www.ig.ca/en/insights/investing/how-long-does-it-take-stock-markets-to-recover-from-a-downturn"}
            ]
        },
        "Estate Planning": {
            "url": "https://www.ig.ca/en/insights/your-financial-life/estate-planning",
            "articles": [
                {"title": "What is estate planning?", "url": "https://www.ig.ca/en/insights/estate-planning/what-is-estate-planning"},
                {"title": "How to prevent your will from being contested", "url": "https://www.ig.ca/en/insights/estate-planning/how-to-prevent-your-will-from-being-contested"},
                {"title": "What happens if you die without a will in Canada?", "url": "https://www.ig.ca/en/insights/estate-planning/what-happens-if-you-die-without-a-will-in-canada"}
            ]
        },
        "Retirement": {
            "url": "https://www.ig.ca/en/insights/your-financial-life/retirement",
            "articles": [
                {"title": "Retirees: what do you do when you have enough?", "url": "https://www.ig.ca/en/insights/retirement/retirees-what-do-you-do-when-you-have-enough"},
                {"title": "Navigating retirement income milestones in Canada", "url": "https://www.ig.ca/en/insights/retirement/milestones"},
                {"title": "How to bridge the financial gap before pension starts", "url": "https://www.ig.ca/en/insights/retirement/bridge-gap"}
            ]
        }
    }

    for k, v in fallback_data.items():
        if k not in dynamic_data or len(dynamic_data[k]["articles"]) < 2:
            dynamic_data[k] = v
    return dynamic_data

ig_master_data = fetch_fully_dynamic_ig_data()

st.markdown("### Configuration & Topic Selection")
c_col1, c_col2, c_col3 = st.columns([2, 2, 1], gap="medium")

with c_col1:
    selected_category = st.selectbox("Category", list(ig_master_data.keys()))

with c_col2:
    writing_tone = st.selectbox(
        "Writing Tone",
        [
            "Advisor Speaking",
            "Hook & Question Driven",
            "Professional & Empathetic",
            "Conversational & Human",
            "Thought Leadership"
        ]
    )

with c_col3:
    model_mode = st.selectbox("Engine Mode", ["Auto (Free First)", "Gemini Flash"])

p_col1, p_col2 = st.columns(2, gap="medium")

with p_col1:
    platforms = st.multiselect(
        "Target Platforms",
        ["LinkedIn", "Facebook", "Instagram", "TikTok", "Twitter"],
        default=["LinkedIn", "Facebook", "Instagram", "TikTok", "Twitter"]
    )

with p_col2:
    category_articles = ig_master_data[selected_category]["articles"]
    article_dict = {art["title"]: art for art in category_articles}
    selected_article_title = st.selectbox("Official Article Topic", list(article_dict.keys()))
    exact_source_url = article_dict[selected_article_title]["url"]

st.markdown("---")

def extract_platform_sections(full_text, target_platforms):
    pattern = re.compile(
        r"(?:^|\n)\s*(?:#{1,4}\s*|\*\*)?(LinkedIn|Facebook|Instagram|TikTok|Twitter)(?:\*\*)?\s*:?\s*(?:\n|$)",
        re.IGNORECASE
    )
    matches = list(pattern.finditer(full_text))
    sections = {}

    if matches:
        for idx, match in enumerate(matches):
            plat = match.group(1).capitalize()
            if plat == "Tiktok":
                plat = "TikTok"
            start = match.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(full_text)
            sections[plat] = full_text[start:end].strip()

    result = {}
    for p in target_platforms:
        result[p] = sections.get(p, full_text.strip())
    return result

def format_hook_first_line(text):
    cleaned = text.strip()
    if not cleaned:
        return cleaned
    lines = [ln.strip() for ln in cleaned.split("\n") if ln.strip()]
    if len(lines) >= 2:
        return f"{lines[0]}\n\n" + "\n\n".join(lines[1:])
    for sep in ["?", "!", "."]:
        if sep in cleaned:
            idx = cleaned.find(sep) + 1
            hook = cleaned[:idx].strip()
            body = cleaned[idx:].strip()
            if hook and body:
                return f"{hook}\n\n{body}"
    return cleaned

def enforce_max_chars(text, max_chars):
    text = text.strip()
    if len(text) <= max_chars:
        return text
    if max_chars <= 100:
        compact = " ".join(text.split()).strip()
        if len(compact) <= max_chars:
            return compact
        cut = compact[:max_chars]
        return cut.rsplit(" ", 1)[0].strip() if " " in cut else cut.strip()
    truncated = text[:max_chars]
    for delim in ["\n\n", "\n", ". ", "? ", "! ", " "]:
        idx = truncated.rfind(delim)
        if idx > int(max_chars * 0.7):
            end_idx = idx + len(delim) if delim in [". ", "? ", "! "] else idx
            return truncated[:end_idx].strip()
    return truncated.strip()

def call_openrouter(api_key, prompt_text, mode):
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://ig-content-studio.onrender.com",
        "X-Title": "IG Advisor Content Studio"
    }
    if mode == "Auto (Free First)":
        candidates = [
            {"model": "google/gemini-2.0-flash-exp:free", "max_tokens": 2200},
            {"model": "meta-llama/llama-3.3-70b-instruct:free", "max_tokens": 2200},
            {"model": "openrouter/free", "max_tokens": 2200},
            {"model": "google/gemini-2.5-flash", "max_tokens": 1600},
        ]
    else:
        candidates = [
            {"model": "google/gemini-2.5-flash", "max_tokens": 1600},
            {"model": "google/gemini-2.0-flash-exp:free", "max_tokens": 2200},
            {"model": "meta-llama/llama-3.3-70b-instruct:free", "max_tokens": 2200},
        ]

    last_err = ""
    for cfg in candidates:
        payload = {
            "model": cfg["model"],
            "messages": [{"role": "user", "content": prompt_text}],
            "max_tokens": cfg["max_tokens"]
        }
        try:
            resp = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=50
            )
            if resp.status_code == 200:
                data = resp.json()
                message = data.get("choices", [{}])[0].get("message", {})
                content = (message.get("content") or "").strip()
                if content:
                    return content, cfg["model"], None
                # Skip reasoning-only / empty responses and try next model
                last_err = f"Model {cfg['model']} returned empty content, switching..."
                continue

            last_err = f"API Error ({resp.status_code}): {resp.text[:300]}"
            if resp.status_code not in (400, 402, 404, 429, 502, 503):
                break
        except Exception as e:
            last_err = f"Request failed on {cfg['model']}: {e}"
    return None, None, last_err

if st.button("Create Content", type="primary"):
    if not OPENROUTER_API_KEY:
        st.error("OPENROUTER_API_KEY missing. Add it in Render Environment Variables.")
    elif not platforms:
        st.warning("Select at least one target platform.")
    else:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }
        article_text = ""
        banner_image_url = ""
        try:
            resp = requests.get(exact_source_url, headers=headers, timeout=8)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p") if p.get_text(strip=True)]
                article_text = "\n\n".join(paragraphs)
                banner_image_url = find_clean_plain_image(soup)
        except Exception:
            pass

        if not article_text.strip():
            article_text = f"Official IG Insights article titled '{selected_article_title}' under {selected_category}."

        tone_map = {
            "Advisor Speaking": "Speak like a real financial advisor giving a calm, authoritative talk to a client.",
            "Hook & Question Driven": "Open with a sharp hook or question on line 1, then break down the article naturally.",
            "Professional & Empathetic": "Write with calm expertise and empathy for everyday financial decisions.",
            "Conversational & Human": "Write as a thoughtful, relatable human with natural phrasing.",
            "Thought Leadership": "Share strategic perspective grounded strictly in the article."
        }

        prompt = f"""
You are an experienced human financial advisor writing social media posts based strictly on the article below.
Target platforms: {', '.join(platforms)}.

Article Title: {selected_article_title}
Article Content:
{article_text[:2000]}

Writing Tone: {writing_tone} ({tone_map.get(writing_tone, '')})

Rules:
1. ZERO emojis anywhere.
2. Line 1 MUST be a standalone hook or thought-provoking question based on the article—challenging a common assumption or real financial decision—followed by a blank line before the body starts.
3. Avoid generic yes/no questions like "Do you know..." or robotic openers.
4. LinkedIn, Facebook, Instagram: <= 2500 characters each, rich and thorough like the original article, include key takeaways, bullet points, and hashtags. No URLs or sales CTAs.
5. TikTok, Twitter: <= 100 characters each total (including hook and hashtags), directly tied to the article.
6. Use exact headers: ### LinkedIn, ### Facebook, ### Instagram, ### TikTok, ### Twitter.
"""

        with st.spinner("Crafting platform content..."):
            raw_output, used_model, err = call_openrouter(OPENROUTER_API_KEY, prompt, model_mode)

        if err or not raw_output:
            st.error(err or "Empty response from model.")
        else:
            parsed = extract_platform_sections(raw_output, platforms)
            final_posts = {}
            for p in platforms:
                txt = parsed.get(p, "")
                if p in ["TikTok", "Twitter"]:
                    final_posts[p] = enforce_max_chars(txt, 100)
                else:
                    final_posts[p] = enforce_max_chars(format_hook_first_line(txt), 2500)

            st.session_state.campaign_result = {
                "model": used_model,
                "title": selected_article_title,
                "url": exact_source_url,
                "category": selected_category,
                "image": banner_image_url,
                "posts": final_posts
            }

# Render persisted result
res = st.session_state.campaign_result
if res:
    st.success(f"Content ready (Engine: {res['model']}).")
    with st.container(border=True):
        st.markdown("### Official Source Reference")
        st.markdown(f"**Source Article:** [{res['title']}]({res['url']})")
        if res["image"]:
            st.image(res["image"], width=300, caption="Clean Article Visual")

    st.markdown("### Generated Platform Content")
    active_plats = list(res["posts"].keys())
    tabs = st.tabs(active_plats)

    for idx, plat in enumerate(active_plats):
        with tabs[idx]:
            content = res["posts"][plat]
            limit = 100 if plat in ["TikTok", "Twitter"] else 2500
            with st.container(border=True):
                st.markdown(f"#### {plat} Post")
                st.caption(f"Character count: {len(content)} / {limit}")
                st.divider()
                st.markdown(content)

            render_exact_copy_button(content, f"{plat}_{idx}")

            col_dl, col_raw = st.columns([1, 2])
            with col_dl:
                st.download_button(
                    label=f"Download {plat} (.txt)",
                    data=content,
                    file_name=f"IG_{plat}_{res['category'].replace(' ', '_')}.txt",
                    mime="text/plain",
                    key=f"dl_{plat}_{idx}"
                )
            with col_raw:
                with st.expander("Exact Raw Text View"):
                    st.text_area("Copy manually", value=content, height=140, key=f"raw_{plat}_{idx}")
