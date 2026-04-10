# DefencePost.in — Full Stack Setup Guide

## Project Structure
```
defencepost/
├── backend/
│   ├── models/          # Database schemas
│   │   ├── Article.js
│   │   ├── User.js
│   │   ├── Subscriber.js
│   │   └── Comment.js
│   ├── routes/          # API endpoints
│   │   ├── auth.js
│   │   ├── articles.js
│   │   └── newsletter.js
│   ├── middleware/
│   │   ├── auth.js      # JWT protection
│   │   └── upload.js    # Image uploads
│   ├── uploads/         # Uploaded images
│   ├── server.js        # Main Express server
│   ├── package.json
│   └── .env.example     # Copy this to .env
└── frontend/
    ├── public/
    │   └── index.html   # Main website
    └── admin/
        └── index.html   # Admin panel
```

---

## STEP 1 — Set Up Free MongoDB Database

1. Go to https://mongodb.com/atlas → Create free account
2. Create a FREE cluster (M0 — always free)
3. Create a database user (username + password)
4. Whitelist all IPs: `0.0.0.0/0`
5. Click "Connect" → "Drivers" → Copy the connection string
6. It looks like: `mongodb+srv://user:password@cluster0.xxxxx.mongodb.net/`
7. Add `/defencepost` at the end

---

## STEP 2 — Configure Environment Variables

```bash
cd backend
cp .env.example .env
# Edit .env and fill in:
# - MONGODB_URI (from Step 1)
# - JWT_SECRET (any random long string)
# - ADMIN_EMAIL and ADMIN_PASSWORD (your login)
```

---

## STEP 3 — Run Locally (for testing)

```bash
# Install dependencies
cd backend
npm install

# Start the server
npm start

# Visit: http://localhost:5000         → Website
# Visit: http://localhost:5000/admin   → Admin Panel
```

---

## STEP 4 — Create Your Admin Account

On first run, open this URL in your browser:

```
POST http://localhost:5000/api/auth/setup
Body: { "name": "Your Name", "email": "admin@defencepost.in", "password": "YourPassword" }
```

Or use this curl command:
```bash
curl -X POST http://localhost:5000/api/auth/setup \
  -H "Content-Type: application/json" \
  -d '{"name":"Your Name","email":"admin@defencepost.in","password":"YourStrongPassword"}'
```

---

## STEP 5 — Deploy FREE on Render.com

1. Go to https://render.com → Create free account
2. Push your project to GitHub (free)
3. In Render → "New Web Service" → Connect GitHub repo
4. Settings:
   - **Root directory**: `backend`
   - **Build command**: `npm install`
   - **Start command**: `node server.js`
5. Add Environment Variables (from your .env file)
6. Click Deploy — your backend is live!

### Connect your frontend:
- Update `FRONTEND_URL` in Render env vars to your domain
- Upload your frontend files to Netlify (drag & drop)
- Set `API` in `frontend/public/index.html` to your Render URL:
  ```js
  const API = 'https://your-app.onrender.com/api';
  ```

---

## HOW TO PUBLISH AN ARTICLE

1. Go to `https://defencepost.in/admin`
2. Login with your admin email + password
3. Click **"Write Article"** in the sidebar
4. Fill in:
   - **Title** — your article headline
   - **Category** — Military, Cyber, etc.
   - **Author** — your name
   - **Excerpt** — short summary (shown on cards)
   - **Content** — full article (supports HTML)
   - **Cover Image** — upload a photo
   - **Tags** — comma separated keywords
5. Set **Status** to **Published**
6. Click **Save Article** ✅
7. Article appears on your website instantly!

---

## API ENDPOINTS

### Public
- `GET /api/articles` — list articles
- `GET /api/articles/:slug` — single article
- `GET /api/articles/stats` — site statistics
- `POST /api/newsletter/subscribe` — subscribe
- `POST /api/newsletter/comment` — submit comment
- `GET /api/newsletter/comments/:id` — article comments

### Admin (requires JWT token)
- `POST /api/auth/login` — login
- `GET /api/auth/me` — get current user
- `GET /api/articles/admin/all` — all articles + drafts
- `POST /api/articles` — create article
- `PUT /api/articles/:id` — update article
- `DELETE /api/articles/:id` — delete article
- `POST /api/articles/upload-image` — upload image
- `GET /api/newsletter/subscribers` — all subscribers
- `GET /api/newsletter/comments` — pending comments
- `PUT /api/newsletter/comments/:id/approve` — approve comment

---

## TECH STACK
- **Backend**: Node.js + Express.js
- **Database**: MongoDB Atlas (free)
- **Auth**: JWT tokens
- **Images**: Multer (local) or upgrade to Cloudinary
- **Frontend**: Vanilla HTML/CSS/JS
- **Hosting**: Render.com (backend) + Netlify (frontend)
