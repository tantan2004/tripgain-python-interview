
import os
import sys
import argparse
import json
import textwrap
from typing import List
import requests
from bs4 import BeautifulSoup

GEMINI_REST_ENDPOINT_TEMPLATE = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_MODEL = "gemini-2.5-flash"  

GEMINI_PROMPT_TEMPLATE = """
Context:
You are a concise, analytical technology writer. Your job is to read the cleaned webpage text below and produce:
  1) A short factual summary consisting of 3 to 5 concise bullet points that capture the article's key facts, trends, or claims.
  2) A single-line analytical insight that interprets the overall theme or trend (one sentence only).
Tone: professional, slightly analytical, neutral (no marketing language).
Structure requirements:
  - Output only the summary bullets and then the insight.
  - Use short, direct bullets (one or two clauses each).
  - Do NOT produce extra explanations.
Focus: technology and societal impact (prioritize technology implications, governance, or business trends when present).
After the cleaned webpage content, produce the requested output.

Begin content:
---
{cleaned_text}
---
Please produce the requested summary and a single-line insight.
"""

def fetch_url(url: str, timeout: int = 15) -> str:
    headers = {
        "User-Agent": "tripgain-gemini-analysis/1.0 (+https://example.com)"
    }
    resp = requests.get(url, headers=headers, timeout=timeout)
    resp.raise_for_status()
    return resp.text

def clean_html_extract_main_text(html: str) -> str:
    """
    Conservative automatic cleaning strategy:
      - Parse HTML with BeautifulSoup
      - Remove script/style/nav/header/footer/aside tags
      - Collect text from <article> if present; else choose the largest continuous block of <p> text
      - Join paragraphs and return cleaned text.
    """
    soup = BeautifulSoup(html, "html5lib")
    for selector in ["script", "style", "nav", "header", "footer", "aside", "noscript"]:
        for tag in soup.find_all(selector):
            tag.decompose()

    for attr in ["sidebar", "advert", "cookie", "header", "footer", "nav", "copyright"]:
        for tag in soup.find_all(attrs={"id": lambda v: v and attr in v.lower()}):
            tag.decompose()
        for tag in soup.find_all(attrs={"class": lambda v: v and attr in " ".join(v).lower()}):
            tag.decompose()

    article = soup.find("article")
    if article:
        paras = article.find_all("p")
        text = "\n\n".join(p.get_text(strip=True) for p in paras if p.get_text(strip=True))
        if len(text.split()) > 50:
            return text

    paragraphs = [p.get_text(strip=True) for p in soup.find_all("p") if p.get_text(strip=True)]
    if not paragraphs:
        body = soup.get_text(separator="\n")
        return "\n".join(line.strip() for line in body.splitlines() if line.strip())

    best_block = ""
    current_block = []
    for p in paragraphs:
        if len(p) < 30 and current_block and len(" ".join(current_block)) > len(best_block):
            best_block = " ".join(current_block)
            current_block = []
        else:
            current_block.append(p)
    if current_block and len(" ".join(current_block)) > len(best_block):
        best_block = " ".join(current_block)

    return best_block

def call_gemini(api_key: str, prompt_text: str, model: str = GEMINI_MODEL) -> dict:
    endpoint = GEMINI_REST_ENDPOINT_TEMPLATE.format(model=model)
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key
    }

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": prompt_text}
                ]
            }
        ]
    }

    r = requests.post(endpoint, headers=headers, json=payload, timeout=60)
    r.raise_for_status()
    return r.json()

def extract_text_from_gemini_response(resp_json: dict) -> str:
    if not resp_json:
        return ""
    try:
        cands = resp_json.get("candidates") or resp_json.get("output") or []
        if isinstance(cands, list) and cands:
            first = cands[0]
            content = first.get("content") or first
            parts = content.get("parts") if isinstance(content, dict) else None
            if parts:
                texts = []
                for p in parts:
                    if isinstance(p, dict) and p.get("text"):
                        texts.append(p.get("text"))
                if texts:
                    return "\n".join(texts)
            if first.get("text"):
                return first.get("text")
    except Exception:
        pass

    try:
        if "output" in resp_json and isinstance(resp_json["output"], dict):
            gens = resp_json["output"].get("generations") or []
            if gens:
                txts = [g.get("text") for g in gens if g.get("text")]
                if txts:
                    return "\n".join(txts)
    except Exception:
        pass

    return json.dumps(resp_json, indent=2)

def normalize_and_format(gemini_text: str) -> (str, List[str], str):
    """
    Expect gemini_text to contain bullets and an insight line.
    We will parse by line, pick any lines starting with bullet characters or dash, else split heuristically.
    Return formatted_output_text, list_of_bullets (exactly 5), insight_line
    """
    lines = [line.strip() for line in gemini_text.splitlines() if line.strip()]
    bullets = []
    insight = ""

    for line in lines:
        if line.startswith(("•", "-", "*")):
            bullets.append(line.lstrip("•-* ").strip())
        elif line.lower().startswith("summary:"):
            continue
        elif line.lower().startswith("insight:") or line.lower().startswith("analysis:"):
            insight = line.split(":", 1)[1].strip()
        else:
            if len(bullets) < 5 and len(line.split()) <= 40:
                bullets.append(line)

    if not insight:
        for line in reversed(lines):
            if len(line.split()) <= 30 and not line.lower().startswith("summary"):
                insight = line
                break

    if len(bullets) < 3:
        import re
        sentences = re.split(r'(?<=[.!?])\s+', " ".join(lines))
        bullets = [s.strip() for s in sentences if s.strip()][:5]

    if len(bullets) >= 5:
        bullets = bullets[:5]
    else:
        while len(bullets) < 5:
            bullets.append("—")  
    output_lines = ["Summary:"]
    for b in bullets:
        output_lines.append(f"• {b}")
    output_lines.append("Insight:")
    output_lines.append(insight if insight else "—")

    final_text = "\n".join(output_lines)
    return final_text, bullets, insight

def main():
    ap = argparse.ArgumentParser(description="Fetch a webpage, clean it, send to Gemini 2.5 Flash and print/save the formatted summary+insight.")
    ap.add_argument("--url", required=True, help="Webpage URL to analyze (one of the allowed sources).")
    ap.add_argument("--api-key", required=False, help="Gemini API key (or set GEMINI_API_KEY env var).")
    ap.add_argument("--model", default=GEMINI_MODEL, help="Gemini model to use.")
    args = ap.parse_args()

    api_key = args.api_key or os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("ERROR: Provide Gemini API key via --api-key or GEMINI_API_KEY environment variable.", file=sys.stderr)
        sys.exit(2)

    try:
        raw_html = fetch_url(args.url)
    except Exception as e:
        print(f"ERROR fetching URL: {e}", file=sys.stderr)
        sys.exit(3)

    cleaned_text = clean_html_extract_main_text(raw_html)
    if not cleaned_text or len(cleaned_text.split()) < 30:
        print("WARNING: extracted content appears short — continuing anyway.")

    prompt = GEMINI_PROMPT_TEMPLATE.format(cleaned_text=cleaned_text)

    try:
        resp_json = call_gemini(api_key=api_key, prompt_text=prompt, model=args.model)
    except Exception as e:
        print(f"ERROR calling Gemini API: {e}", file=sys.stderr)
        sys.exit(4)

    gemini_text = extract_text_from_gemini_response(resp_json)

    final_text, bullets, insight = normalize_and_format(gemini_text)

    print(final_text)

    with open("summary_output.txt", "w", encoding="utf-8") as f:
        f.write(final_text)

if __name__ == "__main__":
    main()
