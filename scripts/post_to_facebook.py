#!/usr/bin/env python3
"""post_to_facebook.py

This script takes the latest generated article from `articles/manifest.json` 
and publishes it to the official Bellonix ALM Facebook Page using the Facebook Graph API.
It is intended to be run as part of the daily GitHub Action after article generation.
"""

import os
import sys
import json
import requests
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MANIFEST_PATH = BASE_DIR / "articles" / "manifest.json"

def get_latest_article():
    if not MANIFEST_PATH.exists():
        print("[error] Manifest manifest.json not found.", file=sys.stderr)
        return None
    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        if not manifest:
            print("[info] Manifest is empty.", file=sys.stderr)
            return None
        # Sort by date (descending) or grab last item
        # Since manifest appends items, last item is the newest
        return manifest[-1]
    except Exception as e:
        print(f"[error] Failed to load manifest: {e}", file=sys.stderr)
        return None

def generate_ai_first_comment(title, summary, lang, gemini_key):
    if not gemini_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
    lang_label = "українською" if lang == "ua" else "English"
    prompt = (
        f"Ти SMM-експерт IT-компанії BELLONIX ALM (автоматизація бізнесу, AI-агенти, CRM, боти). "
        f"Напиши короткий (2-3 речення) живий перший коментар {lang_label} під постом у Facebook зі статтею:\n"
        f"Заголовок: {title}\nОпис: {summary}\n\n"
        f"Коментар має бути по темі, ставити влучне відкрите запитання до власників бізнесу/керівників, "
        f"щоб стимулювати обговорення. Без хештегів і без вітань."
    )
    try:
        r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=20)
        if r.status_code == 200:
            return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[warning] Failed to generate AI comment: {e}", file=sys.stderr)
    return None


def post_first_comment(post_id, comment_text, access_token):
    if not post_id or not comment_text:
        return
    url = f"https://graph.facebook.com/v19.0/{post_id}/comments"
    try:
        r = requests.post(url, data={"message": comment_text, "access_token": access_token}, timeout=15)
        if r.status_code == 200:
            print(f"[success] AI first comment posted under {post_id}")
        else:
            print(f"[warning] Failed to post comment: {r.text}", file=sys.stderr)
    except Exception as e:
        print(f"[warning] Comment request failed: {e}", file=sys.stderr)


def publish_to_facebook(article):
    # FB configuration from GitHub Secrets / Env variables
    page_id = "61591386574434"
    access_token = os.getenv("FACEBOOK_PAGE_ACCESS_TOKEN")
    
    if not access_token:
        print("[warning] FACEBOOK_PAGE_ACCESS_TOKEN is not set. Skipping Facebook auto-posting.", file=sys.stderr)
        return False
        
    title = article.get("title", "New Article")
    summary = article.get("summary", "")
    filename = article.get("file", "")
    lang = article.get("lang", "ua")
    
    # Target URL on our live website
    base_url = "https://bellonixalm.github.io/bellonix-alm-website/articles/"
    article_url = f"{base_url}{filename}"
    
    # Message formatting
    hashtag = "#automation #AI #logistics #FOP" if lang == "en" else "#автоматизація #ШІ #логістика #ФОП #бізнес"
    message = (
        f"📢 {title}\n\n"
        f"📝 {summary}\n\n"
        f"🔗 {article_url}\n\n"
        f"{hashtag} #BellonixALM"
    )
    
    # Facebook Graph API endpoint: post with photo if available, otherwise feed link
    image_rel = article.get("image", "")
    if image_rel and image_rel.startswith("images/"):
        image_url = f"{base_url}{image_rel}"
        url = f"https://graph.facebook.com/v19.0/{page_id}/photos"
        payload = {
            "url": image_url,
            "caption": message,
            "access_token": access_token
        }
    else:
        url = f"https://graph.facebook.com/v19.0/{page_id}/feed"
        payload = {
            "message": message,
            "link": article_url,
            "access_token": access_token
        }
    
    try:
        print(f"[info] Posting article to Facebook: '{title}'...")
        response = requests.post(url, data=payload)
        res_data = response.json()
        
        if response.status_code == 200 and "id" in res_data:
            post_id = res_data.get("post_id") or res_data["id"]
            print(f"[success] Posted successfully! Post ID: {post_id}")
            gemini_key = os.getenv("GEMINI_API_KEY")
            ai_comment = generate_ai_first_comment(title, summary, lang, gemini_key)
            if ai_comment:
                post_first_comment(post_id, ai_comment, access_token)
            return True
        else:
            print(f"[error] Facebook API error: {res_data}", file=sys.stderr)
            return False
            
    except Exception as e:
        print(f"[error] Failed to communicate with Facebook Graph API: {e}", file=sys.stderr)
        return False

def main():
    article = get_latest_article()
    if not article:
        print("[error] No article found to publish.")
        sys.exit(1)
        
    success = publish_to_facebook(article)
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main()
