# AutoPilot AI — Social Media Automation Platform

A full-stack SaaS app that automates social media posting with AI-generated content.

## Stack
- **Backend**: Python / Flask + SQLite
- **Frontend**: Vanilla JS SPA (single `index.html`)
- **AI**: Claude (Anthropic) — falls back to demo mode without key
- **Auth**: Flask sessions + Werkzeug password hashing (bcrypt)
- **Hosting**: Railway, Render, Fly.io (any Python host)

---

## Run Locally

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Create your .env file
cp .env.example .env
# Edit .env and set SESSION_SECRET at minimum

# 3. Start the server
python app.py
```

Open: http://localhost:5000

---

## Deploy to Railway (Recommended — free tier available)

1. Push this folder to a GitHub repo
2. Go to https://railway.app → New Project → Deploy from GitHub repo
3. Railway auto-detects Python and uses the `Procfile`
4. Add environment variables in Railway dashboard:
   - `SESSION_SECRET` (required — generate a random 32+ char string)
   - `ANTHROPIC_API_KEY` (for real AI generation)
   - Others as needed (see .env.example)
5. Railway gives you a public URL instantly

---

## Deploy to Render

1. Push to GitHub
2. Go to https://render.com → New Web Service → connect repo
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app --workers 2 --bind 0.0.0.0:$PORT`
5. Add env vars in Render dashboard

---

## API Keys — What Each Does

| Key | Purpose | Where to Get |
|-----|---------|-------------|
| `SESSION_SECRET` | Signs user cookies | Generate any random string |
| `ANTHROPIC_API_KEY` | Real AI content generation | console.anthropic.com |
| `META_APP_ID/SECRET` | Real Instagram + Facebook OAuth | developers.facebook.com |
| `TIKTOK_CLIENT_KEY/SECRET` | Real TikTok OAuth | developers.tiktok.com |
| `GOOGLE_CLIENT_ID/SECRET` | Real YouTube OAuth | console.cloud.google.com |
| `STRIPE_SECRET_KEY` | Real subscription billing | dashboard.stripe.com |

**Without API keys**: The app runs in demo mode — fully functional UI, fake data for accounts/AI/billing.

---

## Security Notes
- Passwords are hashed with Werkzeug (bcrypt-based) — never stored in plain text
- Sessions use HTTP-only cookies
- `SESSION_COOKIE_SECURE=True` is auto-enabled in production (set `FLASK_ENV=production`)
- File uploads are validated by extension and size-limited to 100MB

---

## Folder Structure

```
autopilot/
├── app.py            ← Complete Flask backend (all API routes)
├── requirements.txt  ← Python dependencies
├── Procfile          ← Gunicorn start command for hosting platforms
├── .env.example      ← Template for environment variables
├── README.md         ← This file
├── static/
│   └── index.html    ← Complete SPA frontend
└── uploads/          ← User media uploads (auto-created)
```
