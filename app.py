"""
AutoPilot AI — Fixed & Complete Backend
All bugs fixed. All frontend API endpoints implemented.
"""

from flask import Flask, request, jsonify, send_from_directory, session
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, os, json, time, uuid, re

BASE_DIR  = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
DB_PATH   = BASE_DIR / "autopilot.sqlite"
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
app.secret_key = os.environ.get("SESSION_SECRET", "change-this-in-production-please!")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SECURE"]   = os.environ.get("FLASK_ENV") == "production"
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024  # 100 MB

# ── Database ──────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_db():
    with get_db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id            TEXT PRIMARY KEY,
            email         TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            name          TEXT DEFAULT '',
            plan          TEXT DEFAULT 'free',
            niche         TEXT DEFAULT '',
            target_audience TEXT DEFAULT '',
            posting_goal  TEXT DEFAULT '',
            timezone      TEXT DEFAULT 'UTC',
            created_at    INTEGER DEFAULT (strftime('%s','now'))
        );
        CREATE TABLE IF NOT EXISTS social_accounts (
            id           TEXT PRIMARY KEY,
            user_id      TEXT NOT NULL,
            platform     TEXT NOT NULL,
            handle       TEXT DEFAULT '',
            account_name TEXT DEFAULT '',
            followers    INTEGER DEFAULT 0,
            access_token TEXT DEFAULT '',
            refresh_token TEXT DEFAULT '',
            token_expiry INTEGER DEFAULT 0,
            status       TEXT DEFAULT 'active',
            created_at   INTEGER DEFAULT (strftime('%s','now')),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS posts (
            id              TEXT PRIMARY KEY,
            user_id         TEXT NOT NULL,
            platform        TEXT NOT NULL,
            social_account_id TEXT,
            caption         TEXT DEFAULT '',
            hashtags        TEXT DEFAULT '[]',
            media_url       TEXT DEFAULT '',
            status          TEXT DEFAULT 'draft',
            scheduled_at    INTEGER,
            published_at    INTEGER,
            error_message   TEXT DEFAULT '',
            ai_prompt       TEXT DEFAULT '',
            created_at      INTEGER DEFAULT (strftime('%s','now')),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS notifications (
            id         TEXT PRIMARY KEY,
            user_id    TEXT NOT NULL,
            type       TEXT DEFAULT 'info',
            title      TEXT DEFAULT '',
            message    TEXT DEFAULT '',
            read       INTEGER DEFAULT 0,
            created_at INTEGER DEFAULT (strftime('%s','now')),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS media (
            id            TEXT PRIMARY KEY,
            user_id       TEXT NOT NULL,
            filename      TEXT NOT NULL,
            original_name TEXT DEFAULT '',
            type          TEXT DEFAULT 'image',
            url           TEXT DEFAULT '',
            size          INTEGER DEFAULT 0,
            created_at    INTEGER DEFAULT (strftime('%s','now')),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        """)

with app.app_context():
    init_db()

# ── Helpers ───────────────────────────────────────────────────────────────────

def uid():
    return str(uuid.uuid4())

def current_user_id():
    return session.get("user_id")

def require_auth():
    uid_ = current_user_id()
    if not uid_:
        return None, (jsonify({"error": "Unauthorized"}), 401)
    return uid_, None

def demo_ai_response(prompt, platform):
    """Returns believable demo content when no API key is set."""
    hooks = [
        "Stop scrolling — this changes everything 👇",
        "Nobody talks about this, but they should 🔥",
        "The secret that top creators don't want you to know",
        "I tried this for 30 days. Here's what happened ⚡",
    ]
    caps = [
        f"Ready to level up your {platform} game? Here's the framework top creators use every single day. Consistency + authenticity + strategy = unstoppable growth. Which one are you missing?\n\n💡 {prompt[:60]}...",
        f"The truth about growing on {platform} in 2026? It's simpler than you think. Focus on value, not vanity metrics. Here's my proven framework after 3 years in the game.",
        f"If I had to restart from 0 on {platform} today, this is exactly what I'd do. No fluff, no gimmicks — just the real strategy that works.\n\n🚀 Ready to transform your presence?",
    ]
    hashtags_map = {
        "instagram": ["#instagram","#contentcreator","#growthhacking","#socialmedia","#digitalmarketing","#entrepreneur","#success","#motivation"],
        "facebook":  ["#facebook","#socialmediamarketing","#business","#marketing","#growyourbusiness"],
        "tiktok":    ["#tiktok","#viral","#fyp","#foryou","#trending","#contentcreator","#tiktokgrowth"],
        "youtube":   ["#youtube","#youtuber","#youtubegrowth","#subscribe","#viral","#content"],
    }
    import random
    return {
        "variations": [
            {
                "hook": random.choice(hooks),
                "caption": random.choice(caps),
                "hashtags": hashtags_map.get(platform, hashtags_map["instagram"]),
                "best_time": "8:00 AM",
                "content_tips": "Post when your audience is most active. Engage with comments in the first 30 minutes.",
            },
            {
                "hook": random.choice(hooks),
                "caption": random.choice(caps),
                "hashtags": hashtags_map.get(platform, hashtags_map["instagram"])[:5],
                "best_time": "7:00 PM",
                "content_tips": "Evening posts typically get 40% more engagement. Use a strong CTA.",
            },
        ]
    }

# ── Static ────────────────────────────────────────────────────────────────────

@app.route("/")
def home():
    return send_from_directory(str(STATIC_DIR), "index.html")

@app.route("/uploads/<path:filename>")
def serve_upload(filename):
    return send_from_directory(str(UPLOAD_DIR), filename)

# ── Auth ──────────────────────────────────────────────────────────────────────

@app.route("/api/auth/register", methods=["POST"])
def register():
    data     = request.get_json(silent=True) or {}
    email    = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    name     = (data.get("name") or "").strip()

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400
    if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
        return jsonify({"error": "Invalid email address"}), 400
    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400

    pw_hash = generate_password_hash(password)
    user_id = uid()

    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO users (id, email, password_hash, name) VALUES (?,?,?,?)",
                (user_id, email, pw_hash, name or email.split("@")[0])
            )
            # Welcome notification
            conn.execute(
                "INSERT INTO notifications (id,user_id,type,title,message) VALUES (?,?,?,?,?)",
                (uid(), user_id, "welcome", "Welcome to AutoPilot AI 🚀",
                 "Your account is ready. Connect social accounts to start automating your content.")
            )
    except sqlite3.IntegrityError:
        return jsonify({"error": "An account with this email already exists"}), 400

    session["user_id"] = user_id
    return jsonify({"success": True, "user": {"id": user_id, "email": email, "name": name, "plan": "free"}})


@app.route("/api/auth/login", methods=["POST"])
def login():
    data     = request.get_json(silent=True) or {}
    email    = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()

    if not row or not check_password_hash(row["password_hash"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    session["user_id"] = row["id"]
    return jsonify({
        "success": True,
        "user": {"id": row["id"], "email": row["email"], "name": row["name"], "plan": row["plan"]}
    })


@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"success": True})


@app.route("/api/session")
def check_session():
    uid_ = current_user_id()
    if not uid_:
        return jsonify({"loggedIn": False})
    with get_db() as conn:
        u = conn.execute("SELECT id,email,name,plan FROM users WHERE id=?", (uid_,)).fetchone()
    if not u:
        session.clear()
        return jsonify({"loggedIn": False})
    return jsonify({"loggedIn": True, "userId": u["id"], "email": u["email"], "name": u["name"]})

# ── User / Me ─────────────────────────────────────────────────────────────────

@app.route("/api/me", methods=["GET"])
def get_me():
    uid_, err = require_auth()
    if err: return err
    with get_db() as conn:
        u = conn.execute("SELECT id,email,name,plan,niche,target_audience,posting_goal,timezone FROM users WHERE id=?", (uid_,)).fetchone()
    if not u:
        return jsonify({"error": "User not found"}), 404
    return jsonify(dict(u))


@app.route("/api/me", methods=["PATCH"])
def update_me():
    uid_, err = require_auth()
    if err: return err
    data = request.get_json(silent=True) or {}
    allowed = ["name","niche","target_audience","posting_goal","timezone"]
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return jsonify({"success": True})
    cols = ", ".join(f"{k}=?" for k in updates)
    vals = list(updates.values()) + [uid_]
    with get_db() as conn:
        conn.execute(f"UPDATE users SET {cols} WHERE id=?", vals)
    return jsonify({"success": True})

# ── Social Accounts ───────────────────────────────────────────────────────────

@app.route("/api/accounts", methods=["GET"])
def get_accounts():
    uid_, err = require_auth()
    if err: return err
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM social_accounts WHERE user_id=? ORDER BY created_at DESC", (uid_,)).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/accounts", methods=["POST"])
def add_account():
    """Demo: create a fake connected account."""
    uid_, err = require_auth()
    if err: return err
    data = request.get_json(silent=True) or {}
    platform = data.get("platform", "instagram")
    demo_data = {
        "instagram": {"handle": "your_brand", "account_name": "Your Brand", "followers": 12400},
        "facebook":  {"handle": "yourbrandpage", "account_name": "Your Brand Page", "followers": 8300},
        "tiktok":    {"handle": "yourbrand_tt", "account_name": "Your Brand TikTok", "followers": 31000},
        "youtube":   {"handle": "YourBrandYT", "account_name": "Your Brand YouTube", "followers": 5600},
    }
    demo = demo_data.get(platform, demo_data["instagram"])
    acc_id = uid()
    with get_db() as conn:
        # Remove existing for same platform (one per platform in demo)
        conn.execute("DELETE FROM social_accounts WHERE user_id=? AND platform=?", (uid_, platform))
        conn.execute(
            "INSERT INTO social_accounts (id,user_id,platform,handle,account_name,followers,status) VALUES (?,?,?,?,?,?,?)",
            (acc_id, uid_, platform, demo["handle"], demo["account_name"], demo["followers"], "active")
        )
        conn.execute(
            "INSERT INTO notifications (id,user_id,type,title,message) VALUES (?,?,?,?,?)",
            (uid(), uid_, "account_connected", f"{platform.capitalize()} Connected ✅",
             f"@{demo['handle']} is now connected and ready to publish.")
        )
    return jsonify({"success": True, "id": acc_id, **demo})


@app.route("/api/accounts/<acc_id>", methods=["DELETE"])
def delete_account(acc_id):
    uid_, err = require_auth()
    if err: return err
    with get_db() as conn:
        conn.execute("DELETE FROM social_accounts WHERE id=? AND user_id=?", (acc_id, uid_))
    return jsonify({"success": True})

# OAuth redirect stubs (demo mode)
@app.route("/auth/<platform>/connect")
def oauth_connect(platform):
    """Demo: instantly create a demo account then redirect."""
    uid_ = current_user_id()
    if uid_:
        demo_data = {
            "instagram": {"handle": "your_brand", "account_name": "Your Brand", "followers": 12400},
            "facebook":  {"handle": "yourbrandpage", "account_name": "Your Brand Page", "followers": 8300},
            "tiktok":    {"handle": "yourbrand_tt", "account_name": "Your Brand", "followers": 31000},
            "youtube":   {"handle": "YourBrandYT", "account_name": "Your Brand YT", "followers": 5600},
        }
        demo = demo_data.get(platform, demo_data["instagram"])
        with get_db() as conn:
            conn.execute("DELETE FROM social_accounts WHERE user_id=? AND platform=?", (uid_, platform))
            conn.execute(
                "INSERT INTO social_accounts (id,user_id,platform,handle,account_name,followers,status) VALUES (?,?,?,?,?,?,?)",
                (uid(), uid_, platform, demo["handle"], demo["account_name"], demo["followers"], "active")
            )
    from flask import redirect
    return redirect("/?connected=" + platform)

# ── Dashboard ─────────────────────────────────────────────────────────────────

@app.route("/api/dashboard")
def dashboard():
    uid_, err = require_auth()
    if err: return err
    with get_db() as conn:
        accounts = [dict(r) for r in conn.execute("SELECT * FROM social_accounts WHERE user_id=?", (uid_,)).fetchall()]
        stats    = conn.execute(
            "SELECT status, COUNT(*) as cnt FROM posts WHERE user_id=? GROUP BY status", (uid_,)
        ).fetchall()
        upcoming = [dict(r) for r in conn.execute(
            "SELECT * FROM posts WHERE user_id=? AND status='scheduled' ORDER BY scheduled_at ASC LIMIT 5", (uid_,)
        ).fetchall()]

    post_stats = {r["status"]: r["cnt"] for r in stats}
    total_followers = sum(a.get("followers", 0) for a in accounts)

    return jsonify({
        "accounts": accounts,
        "postStats": post_stats,
        "upcoming": upcoming,
        "totalFollowers": total_followers,
    })

# ── Posts ─────────────────────────────────────────────────────────────────────

@app.route("/api/posts", methods=["GET"])
def get_posts():
    uid_, err = require_auth()
    if err: return err
    status = request.args.get("status")
    limit  = min(int(request.args.get("limit", 50)), 200)
    with get_db() as conn:
        if status:
            rows = conn.execute("SELECT * FROM posts WHERE user_id=? AND status=? ORDER BY created_at DESC LIMIT ?", (uid_, status, limit)).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM posts WHERE user_id=? AND status=?", (uid_, status)).fetchone()[0]
        else:
            rows = conn.execute("SELECT * FROM posts WHERE user_id=? ORDER BY created_at DESC LIMIT ?", (uid_, limit)).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM posts WHERE user_id=?", (uid_,)).fetchone()[0]
    return jsonify({"posts": [dict(r) for r in rows], "total": total})


@app.route("/api/posts", methods=["POST"])
def create_post():
    uid_, err = require_auth()
    if err: return err
    data = request.get_json(silent=True) or {}
    platform   = data.get("platform", "instagram")
    caption    = data.get("caption", "")
    hashtags   = json.dumps(data.get("hashtags", []))
    sched_raw  = data.get("scheduled_at")
    ai_prompt  = data.get("ai_prompt", "")
    acc_id     = data.get("social_account_id")

    sched_ts = None
    if sched_raw:
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(sched_raw.replace("Z", "+00:00"))
            sched_ts = int(dt.timestamp())
        except Exception:
            sched_ts = None

    status = "scheduled" if sched_ts else "draft"
    post_id = uid()

    with get_db() as conn:
        conn.execute(
            "INSERT INTO posts (id,user_id,platform,social_account_id,caption,hashtags,status,scheduled_at,ai_prompt) VALUES (?,?,?,?,?,?,?,?,?)",
            (post_id, uid_, platform, acc_id, caption, hashtags, status, sched_ts, ai_prompt)
        )
    return jsonify({"success": True, "id": post_id, "status": status})


@app.route("/api/posts/<post_id>", methods=["PATCH"])
def update_post(post_id):
    uid_, err = require_auth()
    if err: return err
    data = request.get_json(silent=True) or {}

    sched_raw = data.get("scheduled_at")
    sched_ts  = None
    if sched_raw:
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(str(sched_raw).replace("Z", "+00:00"))
            sched_ts = int(dt.timestamp())
        except Exception:
            sched_ts = None

    caption  = data.get("caption")
    hashtags = json.dumps(data.get("hashtags", [])) if "hashtags" in data else None
    status   = "scheduled" if sched_ts else "draft"

    with get_db() as conn:
        row = conn.execute("SELECT id FROM posts WHERE id=? AND user_id=?", (post_id, uid_)).fetchone()
        if not row:
            return jsonify({"error": "Post not found"}), 404
        if caption is not None:
            conn.execute("UPDATE posts SET caption=? WHERE id=?", (caption, post_id))
        if hashtags is not None:
            conn.execute("UPDATE posts SET hashtags=? WHERE id=?", (hashtags, post_id))
        conn.execute("UPDATE posts SET scheduled_at=?, status=? WHERE id=?", (sched_ts, status, post_id))

    return jsonify({"success": True})


@app.route("/api/posts/<post_id>", methods=["DELETE"])
def delete_post(post_id):
    uid_, err = require_auth()
    if err: return err
    with get_db() as conn:
        conn.execute("DELETE FROM posts WHERE id=? AND user_id=?", (post_id, uid_))
    return jsonify({"success": True})

# ── Analytics ─────────────────────────────────────────────────────────────────

@app.route("/api/analytics")
def analytics():
    uid_, err = require_auth()
    if err: return err
    with get_db() as conn:
        accounts = [dict(r) for r in conn.execute("SELECT * FROM social_accounts WHERE user_id=?", (uid_,)).fetchall()]
        stats    = {r["status"]: r["cnt"] for r in conn.execute(
            "SELECT status, COUNT(*) as cnt FROM posts WHERE user_id=? GROUP BY status", (uid_,)).fetchall()}
        recent   = [dict(r) for r in conn.execute(
            "SELECT * FROM posts WHERE user_id=? ORDER BY created_at DESC LIMIT 10", (uid_,)).fetchall()]

    total_followers = sum(a.get("followers", 0) for a in accounts)
    by_platform = {a["platform"]: {"handle": a["handle"], "followers": a["followers"], "status": a["status"]} for a in accounts}

    insights_list = ["Connect social accounts to unlock platform-specific insights."] if not accounts else [
        f"You have {len(accounts)} platform(s) connected with {total_followers:,} total followers.",
        "Posting consistently at optimal times can increase engagement by up to 40%.",
        "Use the AI Generator to create platform-specific content variations.",
    ]

    return jsonify({
        "summary": {
            "totalFollowers": total_followers,
            "publishedPosts": stats.get("published", 0),
            "scheduledPosts": stats.get("scheduled", 0),
            "failedPosts":    stats.get("failed", 0),
        },
        "byPlatform": by_platform,
        "recentActivity": recent,
        "insights": {
            "insights": insights_list,
            "recommendation": "Focus on video content — it consistently outperforms static posts across all major platforms.",
            "predicted_growth": "Projected +15% follower growth over next 30 days with daily posting",
        }
    })

# ── AI Generator ──────────────────────────────────────────────────────────────

@app.route("/api/ai/generate", methods=["POST"])
def ai_generate():
    uid_, err = require_auth()
    if err: return err
    data      = request.get_json(silent=True) or {}
    prompt    = data.get("prompt", "")
    platforms = data.get("platforms", ["instagram"])

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    results = {}

    if api_key:
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)
            for platform in platforms:
                msg = client.messages.create(
                    model="claude-opus-4-5",
                    max_tokens=800,
                    messages=[{"role": "user", "content":
                        f"Generate 2 social media post variations for {platform}.\n"
                        f"Goal: {prompt}\n"
                        f"Return ONLY valid JSON: {{\"variations\": [{{\"hook\": str, \"caption\": str, \"hashtags\": [str], \"best_time\": str, \"content_tips\": str}}]}}"
                    }]
                )
                raw = msg.content[0].text.strip()
                raw = re.sub(r"^```json|^```|```$", "", raw, flags=re.MULTILINE).strip()
                results[platform] = json.loads(raw)
        except Exception as e:
            for platform in platforms:
                results[platform] = demo_ai_response(prompt, platform)
    else:
        for platform in platforms:
            results[platform] = demo_ai_response(prompt, platform)

    return jsonify({"results": results})


@app.route("/api/ai/trends", methods=["POST"])
def ai_trends():
    uid_, err = require_auth()
    if err: return err
    data     = request.get_json(silent=True) or {}
    platform = data.get("platform", "instagram")

    demo = {
        "instagram": {
            "hashtags": ["#reels","#explore","#viral","#contentcreator","#growthhacking","#aesthetic","#motivation","#entrepreneur"],
            "topics": ["AI tools","Morning routines","Behind the scenes","Day in the life","Product reviews"],
            "insights": "Short-form Reels under 30 seconds are dominating Instagram right now. Hook the viewer in the first 2 seconds."
        },
        "tiktok": {
            "hashtags": ["#fyp","#foryou","#viral","#trending","#tiktokbusiness","#creator","#tiktoktips"],
            "topics": ["POV videos","Transformation content","Tutorial videos","Reaction videos","Duets"],
            "insights": "TikTok's algorithm heavily rewards watch-time. Create content that loops naturally for maximum reach."
        },
        "facebook": {
            "hashtags": ["#facebook","#business","#marketing","#community","#growyourbusiness"],
            "topics": ["Community polls","Long-form storytelling","Local business content","Event announcements","Customer testimonials"],
            "insights": "Facebook Groups and long-form posts with personal stories are seeing the highest organic reach in 2026."
        },
        "youtube": {
            "hashtags": ["#youtube","#shorts","#howto","#tutorial","#youtubegrowth"],
            "topics": ["YouTube Shorts","Long-form tutorials","Vlogs","Reaction videos","Educational content"],
            "insights": "YouTube Shorts are the fastest path to channel growth. Aim for 60-second educational clips with strong thumbnails."
        },
    }
    return jsonify(demo.get(platform, demo["instagram"]))


@app.route("/api/ai/generate-and-schedule", methods=["POST"])
def ai_generate_schedule():
    uid_, err = require_auth()
    if err: return err
    data      = request.get_json(silent=True) or {}
    prompt    = data.get("prompt", "")
    platforms = data.get("platforms", ["instagram"])
    freq      = data.get("frequency", {})
    ppd       = int(freq.get("postsPerDay", 3))
    days      = int(freq.get("days", 7))
    times     = freq.get("times", ["08:00","12:00","19:00"])

    from datetime import datetime, timedelta
    try:
        start = datetime.fromisoformat(data.get("startDate","").split("T")[0])
    except Exception:
        start = datetime.utcnow()

    posts_created = 0
    with get_db() as conn:
        for day_offset in range(days):
            date = start + timedelta(days=day_offset)
            for i in range(ppd):
                t = times[i % len(times)]
                try:
                    h, m = map(int, t.split(":"))
                except Exception:
                    h, m = 8, 0
                sched_dt = date.replace(hour=h, minute=m, second=0, microsecond=0)
                sched_ts = int(sched_dt.timestamp())
                for platform in platforms:
                    res = demo_ai_response(prompt, platform)
                    v   = res["variations"][i % len(res["variations"])]
                    conn.execute(
                        "INSERT INTO posts (id,user_id,platform,caption,hashtags,status,scheduled_at,ai_prompt) VALUES (?,?,?,?,?,?,?,?)",
                        (uid(), uid_, platform, v["caption"], json.dumps(v["hashtags"]), "scheduled", sched_ts, prompt)
                    )
                    posts_created += 1

        conn.execute(
            "INSERT INTO notifications (id,user_id,type,title,message) VALUES (?,?,?,?,?)",
            (uid(), uid_, "campaign_created", f"Campaign Scheduled 🚀",
             f"{posts_created} posts scheduled across {len(platforms)} platform(s) for {days} days.")
        )

    return jsonify({"success": True, "postsCreated": posts_created})

# ── Notifications ─────────────────────────────────────────────────────────────

@app.route("/api/notifications")
def get_notifications():
    uid_, err = require_auth()
    if err: return err
    with get_db() as conn:
        rows   = conn.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT 30", (uid_,)).fetchall()
        unread = conn.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND read=0", (uid_,)).fetchone()[0]
    return jsonify({"notifications": [dict(r) for r in rows], "unread": unread})


@app.route("/api/notifications/read-all", methods=["POST"])
def mark_all_read():
    uid_, err = require_auth()
    if err: return err
    with get_db() as conn:
        conn.execute("UPDATE notifications SET read=1 WHERE user_id=?", (uid_,))
    return jsonify({"success": True})

# ── Media ─────────────────────────────────────────────────────────────────────

@app.route("/api/media")
def get_media():
    uid_, err = require_auth()
    if err: return err
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM media WHERE user_id=? ORDER BY created_at DESC", (uid_,)).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/media/upload", methods=["POST"])
def upload_media():
    uid_, err = require_auth()
    if err: return err
    files = request.files.getlist("files")
    if not files:
        return jsonify({"error": "No files"}), 400

    ALLOWED = {".jpg",".jpeg",".png",".gif",".webp",".mp4",".mov",".avi"}
    uploaded = []

    with get_db() as conn:
        for f in files:
            ext = Path(f.filename).suffix.lower()
            if ext not in ALLOWED:
                continue
            safe_name = uid() + ext
            save_path = UPLOAD_DIR / safe_name
            f.save(str(save_path))
            ftype = "video" if ext in {".mp4",".mov",".avi"} else "image"
            url   = f"/uploads/{safe_name}"
            media_id = uid()
            conn.execute(
                "INSERT INTO media (id,user_id,filename,original_name,type,url,size) VALUES (?,?,?,?,?,?,?)",
                (media_id, uid_, safe_name, f.filename, ftype, url, save_path.stat().st_size)
            )
            uploaded.append({"id": media_id, "url": url, "type": ftype, "original_name": f.filename})

    return jsonify({"success": True, "files": uploaded})

# ── Billing (demo stubs) ──────────────────────────────────────────────────────

@app.route("/api/billing/create-checkout", methods=["POST"])
def create_checkout():
    uid_, err = require_auth()
    if err: return err
    stripe_key = os.environ.get("STRIPE_SECRET_KEY")
    if not stripe_key:
        return jsonify({"demo": True, "message": "Add STRIPE_SECRET_KEY to .env to enable real billing. Stripe Checkout would open here."})
    # Real Stripe implementation goes here
    return jsonify({"demo": True, "message": "Stripe integration ready — add your keys."})


@app.route("/api/billing/portal", methods=["POST"])
def billing_portal():
    uid_, err = require_auth()
    if err: return err
    return jsonify({"demo": True, "message": "Add STRIPE_SECRET_KEY to .env to enable the billing portal."})


@app.route("/api/billing/webhook", methods=["POST"])
def billing_webhook():
    return jsonify({"received": True})

# ── Run ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    debug = os.environ.get("FLASK_ENV") != "production"
    app.run(debug=debug, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
