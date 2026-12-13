# Deploying Data Science Learning OS to Streamlit Community Cloud

Follow these steps to publish your app online with persistent cloud PostgreSQL storage and password protection.

---

## Step 1: Create a Free Cloud PostgreSQL Database

Streamlit Community Cloud resets local files whenever an app sleeps or redeploys, so connect a free managed PostgreSQL database (Supabase or Neon):

### Option A — Supabase (Free Tier)
1. Sign up at [supabase.com](https://supabase.com) and create a new project.
2. Open **Project Settings → Database → Connection string → URI** (use the **Transaction / Session Pooler** URI if IPv4 compatibility is needed).
3. Copy the URI and replace `[YOUR-PASSWORD]` with your database password.
   Example:
   `postgresql://postgres.xxxx:YOUR_PASSWORD@aws-0-region.pooler.supabase.com:5432/postgres?sslmode=require`

### Option B — Neon (Free Tier)
1. Sign up at [neon.tech](https://neon.tech) and create a project.
2. Copy the **Connection string** (`postgresql://...?sslmode=require`).

> When `DATABASE_URL` is set, the app automatically creates all tables and seeds the 13 roadmap stages, 115 checklist sub-topics, and 129 interview questions on first launch.

---

## Step 2: Push Your Project to GitHub

1. Create a new empty repository on [github.com/new](https://github.com/new) (Public or Private; do **not** initialize with a README).
2. In PowerShell inside `c:\data_science_tracker`, set your Git identity (one time, if not set yet):
   ```powershell
   git config user.name "Your Name"
   git config user.email "you@example.com"
   ```
3. Commit and push to GitHub:
   ```powershell
   git add .
   git commit -m "Initial deployable Data Science Learning OS"
   git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
   git push -u origin main
   ```

*(Your `.gitignore` automatically excludes `.venv/`, `data/*.db`, `assets/custom_hero.*`, and `.streamlit/secrets.toml`.)*

---

## Step 3: Deploy on Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
2. Click **Create app → Yup, I have an app**.
3. Choose:
   - **Repository:** `<YOUR_USERNAME>/<YOUR_REPO>`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. Open **Advanced settings** (or **App Settings → Secrets** after creating) and paste:
   ```toml
   APP_PASSWORD = "your-strong-login-password"
   DATABASE_URL = "postgresql://..."
   ```
5. Click **Deploy!**

---

## Step 4: Customize Your Wallpaper in the Cloud (Optional)

- Your bundled Spider-Tech background (`assets/spider_hero.png`) deploys automatically.
- To use an Andrew Garfield *Amazing Spider-Man* background wallpaper in the cloud, open **🖼️ Theme Background Image** in the sidebar and paste a direct `https://` image URL (saved in your PostgreSQL database so it persists across restarts).
