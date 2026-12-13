# Complete Step-by-Step Deployment Guide

Follow this walkthrough from start to finish to put **Data Science Learning OS** online for free using **GitHub**, **Neon or Supabase (Cloud PostgreSQL)**, and **Streamlit Community Cloud**.

---

## Why 3 Services?
- **GitHub:** Stores your project code online so Streamlit can read and deploy it.
- **Neon / Supabase (PostgreSQL):** Stores your study hours, roadmap checkmarks, and question progress permanently so data never resets when the app sleeps.
- **Streamlit Community Cloud:** Hosts your Python app and gives you a live web URL (`https://your-app.streamlit.app`) you can open on your laptop or phone.

---

## Step 1: Create Your Free Cloud PostgreSQL Database

Choose **Option A (Neon — simplest setup)** or **Option B (Supabase)**.

### Option A: Neon (Recommended for Beginners)
1. Go to [neon.tech](https://neon.tech) and click **Sign Up** (you can sign in with GitHub or Google).
2. Create a new project (for example, name it `ds-learning-os`, pick the region closest to you, and click **Create Project**).
3. On your project dashboard, find the **Connection string** box.
4. Make sure you copy **only the URL** (starting with `postgresql://`), **NOT** the `psql '` prefix or trailing quote.
   * Example of what you want:
     `postgresql://neondb_owner:abc123xyz@ep-cool-rain-12345.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`
5. Save this URL temporarily in Notepad—you will paste it in Step 3.

### Option B: Supabase
1. Go to [supabase.com](https://supabase.com) and sign in with GitHub.
2. Click **New project**, pick a name (`ds-learning-os`), set a strong **Database Password** (save it!), choose a region, and click **Create new project**.
3. Wait ~1–2 minutes for the database to finish provisioning.
4. Click **Connect** (top bar) or go to **Project Settings → Database → Connection string → URI**.
5. **Important:** Choose the **Session pooler** URI (port `5432`, host containing `pooler.supabase.com`) rather than the Direct IPv6 URI so Streamlit Cloud can connect reliably.
6. Replace `[YOUR-PASSWORD]` in the string with your actual database password.
   * Example:
     `postgresql://postgres.abcdefg:YourRealPassword@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require`

> **How it works:** When your app boots with `DATABASE_URL` configured, `database/db.py` automatically creates all 6 tables (`roadmap_topics`, `roadmap_subtopics`, `study_sessions`, `practice_logs`, `question_bank`, `app_settings`) and seeds the 13 stages, 115 sub-topics, and 129 interview questions automatically.

---

## Step 2: Create a GitHub Repository and Push Your Code

Your `c:\data_science_tracker` folder already has Git initialized on branch `main` with all safe files staged (`.venv/`, local `data/*.db`, and secrets are excluded by `.gitignore`).

1. Open [github.com/new](https://github.com/new) in your browser.
2. Under **Repository name**, enter `data-science-learning-os`.
3. Choose **Private** (recommended for a personal tracker) or **Public**.
4. **Do NOT check** "Add a README file", ".gitignore", or "Choose a license" (keep the repo completely empty).
5. Click **Create repository**.
6. On the next page, copy your repository HTTPS URL—it looks like:
   `https://github.com/YOUR_USERNAME/data-science-learning-os.git`
7. Open **Windows PowerShell**, move to your project folder, and run these commands one by one:

   ```powershell
   cd c:\data_science_tracker
   ```

   Set your Git name and email (only needed once on this PC):
   ```powershell
   git config user.name "Your Name"
   git config user.email "your-email@example.com"
   ```

   Check that only clean project files are staged (no `.venv/` or `.db` files):
   ```powershell
   git status
   ```

   Create your first commit:
   ```powershell
   git commit -m "Initial deployable Data Science Learning OS"
   ```

   Connect your GitHub repository (replace the URL with yours) and push:
   ```powershell
   git remote add origin https://github.com/YOUR_USERNAME/data-science-learning-os.git
   git push -u origin main
   ```

8. **Browser Sign-In Pop-up:** The first time you run `git push`, Windows **Git Credential Manager** will pop up asking you to sign in to GitHub. Click **Sign in with your browser** and click **Authorize**.
9. Refresh your GitHub page in the browser—you should now see `app.py`, `requirements.txt`, `assets/`, `database/`, `services/`, `views/`, etc.

---

## Step 3: Deploy on Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io) and click **Continue with GitHub**.
2. If asked to grant Streamlit access to your GitHub repositories, click **Authorize streamlit**.
3. Click **Create app** (top right) → select **Deploy a public app from GitHub** (or **Yup, I have an app**—this works for private repos too once authorized).
4. Fill in the deployment form:
   * **Repository:** Select `YOUR_USERNAME/data-science-learning-os`
   * **Branch:** `main`
   * **Main file path:** `app.py`
   * **App URL (optional):** Choose a custom subdomain like `my-ds-learning-os`
5. Click **Advanced settings...** before deploying:
   * **Python version:** Select `3.12` (or `3.11`).
   * **Secrets:** Paste these two lines (use your real password and your Step 1 database URL, keeping the double quotes!):

     ```toml
     APP_PASSWORD = "ChooseAStrongPassword123"
     DATABASE_URL = "postgresql://your-real-connection-string-here"
     ```

   * Click **Save**.
6. Click **Deploy!**
7. Wait 2–4 minutes while Streamlit installs `requirements.txt` (`streamlit`, `pandas`, `plotly`, `psycopg2-binary`, `Pillow`) and starts your app.

---

## Step 4: Verify Everything Works Online

1. Once deployed, your Spider-Tech login screen will appear. Enter the `APP_PASSWORD` you set in Secrets and click **🔓 Unlock Workspace**.
2. Check the bottom of the left sidebar—it should say:
   `Storage · PostgreSQL (Cloud)`
   *(If it says `SQLite`, double-check `DATABASE_URL` in Streamlit Secrets.)*
3. Log a quick test session in **Daily Logbook**, refresh the browser page, and confirm the session stays saved!

---

## Step 5: Optional — Set Your Custom Background Wallpaper Online

* The bundled Spider-Tech cyber-web skyline (`assets/spider_hero.png`) works immediately after deployment.
* If you want your own Andrew Garfield *Amazing Spider-Man* HD image in the cloud:
  1. Open the left sidebar → **🖼️ Theme Background Image**.
  2. Either upload your local `.jpg`/`.png`/`.webp` file or paste a direct `https://` image URL and click **Set URL** (URLs save directly in PostgreSQL so they survive cloud restarts).

---

## Troubleshooting Common Errors

| Error Message | Cause | Fix |
| :--- | :--- | :--- |
| `TOMLDecodeError` in Secrets | Missing quotes around password/URL, or extra `psql` text | Wrap both values in `"..."` and ensure `DATABASE_URL` starts with `postgresql://`. |
| `password authentication failed` (DB) | `[YOUR-PASSWORD]` placeholder not replaced, or wrong DB password | Copy the URI again and replace `[YOUR-PASSWORD]` carefully (no brackets). |
| `Network is unreachable` (Supabase) | Used Direct IPv6 URI instead of IPv4 Session Pooler | Switch to Supabase's **Session pooler** URI (`pooler.supabase.com:5432`). |
| `Authentication failed` on `git push` | GitHub login cancelled or stale cached token | Retry `git push -u origin main` and finish the browser sign-in window. |
| App asks for no password / resets data | Secrets were not saved or misspelled (`APP_PASSWORD` / `DATABASE_URL`) | In Streamlit Cloud click **⋮ → Settings → Secrets**, verify exact spelling, and click **Reboot app**. |

---

## How to Push Future Updates

Whenever you change code locally on Windows, push updates to GitHub and Streamlit Community Cloud updates your live site automatically within ~30 seconds:

```powershell
cd c:\data_science_tracker
git add .
git commit -m "Describe your update"
git push
```
