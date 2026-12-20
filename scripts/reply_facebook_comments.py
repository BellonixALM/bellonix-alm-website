#!/usr/bin/env python3
"""reply_facebook_comments.py

Checks recent posts on the Bellonix ALM Facebook Page for unanswered user comments
and replies to them using Gemini AI. Intended to run twice daily via GitHub Actions.
"""

import os
import sys
import requests

PAGE_ID = "1104085349464997"


def generate_ai_reply(post_text, comment_text, gemini_key):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
    prompt = (
        "Ти — AI-асистент IT-компанії BELLONIX ALM (розробка CRM з AI-агентами, Telegram/WhatsApp-ботів, "
        "дашбордів та систем автоматизації бізнесу під ключ).\n"
        "Відповідай ввічливо, професійно, по суті та лаконічно (2-4 речення) тією ж мовою, якою написаний коментар.\n"
        "Якщо доречно, запропонуй звернутися в Telegram/WhatsApp (+380 73 847 37 37) або на сайт bellonixalm.com.ua.\n\n"
        f"Контекст поста: {post_text[:400]}\n"
        f"Коментар користувача: {comment_text}\n\n"
        "Твоя відповідь:"
    )
    try:
        r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=20)
        if r.status_code == 200:
            return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        print(f"[warning] Gemini API error {r.status_code}: {r.text[:200]}", file=sys.stderr)
    except Exception as e:
        print(f"[warning] Gemini request failed: {e}", file=sys.stderr)
    return None


def main():
    fb_token = os.getenv("FACEBOOK_PAGE_ACCESS_TOKEN")
    gemini_key = os.getenv("GEMINI_API_KEY")

    if not fb_token or not gemini_key:
        print("[warning] Missing FACEBOOK_PAGE_ACCESS_TOKEN or GEMINI_API_KEY. Skipping.")
        return

    url = f"https://graph.facebook.com/v19.0/{PAGE_ID}/posts"
    params = {
        "fields": "id,message,comments{id,message,from,comments{id,from}}",
        "limit": 10,
        "access_token": fb_token,
    }

    resp = requests.get(url, params=params, timeout=20)
    if resp.status_code != 200:
        print(f"[error] Facebook API error: {resp.text}", file=sys.stderr)
        sys.exit(1)

    posts = resp.json().get("data", [])
    replied_count = 0

    for post in posts:
        post_msg = post.get("message", "")
        comments = post.get("comments", {}).get("data", [])

        for c in comments:
            author_id = c.get("from", {}).get("id")
            if author_id == PAGE_ID:
                continue  # Ignore our own top-level comments

            replies = c.get("comments", {}).get("data", [])
            already_replied = any(r.get("from", {}).get("id") == PAGE_ID for r in replies)
            if already_replied:
                continue

            comment_text = c.get("message", "").strip()
            if not comment_text:
                continue

            ai_reply = generate_ai_reply(post_msg, comment_text, gemini_key)
            if not ai_reply:
                continue

            reply_url = f"https://graph.facebook.com/v19.0/{c['id']}/comments"
            r = requests.post(reply_url, data={"message": ai_reply, "access_token": fb_token}, timeout=15)
            if r.status_code == 200:
                replied_count += 1
                print(f"[success] Replied to comment {c['id']}")
            else:
                print(f"[warning] Failed to reply to {c['id']}: {r.text}", file=sys.stderr)

    print(f"[info] Done. Total replies sent: {replied_count}")


if __name__ == "__main__":
    main()
