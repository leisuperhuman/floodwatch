# Flood Watch - Progress Log

## Current Status (Dec 7, 2026)

### ✅ Completed
- [x] Phase 1: Neon DB connected (PostgreSQL cloud database)
- [x] Phase 2: Code pushed to GitHub (`leisuperhuman/floodwatch`)
- [x] Phase 3: API deployed to Render (https://floodwatch-wnnd.onrender.com)
- [x] Health check working: `/health` returns `{"status": "ok"}`
- [x] Risk endpoint working: `/risk/zomba_plain` returns JSON (currently serving mock data due to Open-Meteo 429 rate limit)
- [x] Fixed NumPy truthiness bug in `engine.py`
- [x] Added caching + graceful fallback in `ingestion.py`

### 🔄 In Progress
- [ ] Open-Meteo API still throttling Render's IP (429 errors)
  - Cache TTL: 1 hour
  - Fallback: serving mock data (shows "low" risk)
  - Expected to resolve within ~1 hour or when scheduler runs

### ⏳ Next Steps (Tomorrow)
1. **Option A**: Wire daily scheduler (GitHub Actions cron at 06:00 CAT)
2. **Option B**: Add `data_unavailable` honesty flag (fallback shows "unknown" not "low")
3. **Option C**: Deploy AEDO dashboard to Streamlit Cloud

## Environment Variables (Render)
- `DATABASE_URL`: Neon connection string (postgresql://neondb_owner:...)
- `AT_USERNAME`: sandbox (not yet set)
- `AT_API_KEY`: (not yet set)

## Key URLs
- Live API: https://floodwatch-wnnd.onrender.com
- Health check: https://floodwatch-wnnd.onrender.com/health
- Risk endpoint: https://floodwatch-wnnd.onrender.com/risk/zomba_plain
- GitHub repo: https://github.com/leisuperhuman/floodwatch
- Neon console: https://console.neon.tech

## Known Issues
- Open-Meteo 429 rate limit on Render free tier (shared IP)
- Fallback mock data returns "low" risk (should be "unknown" for honesty)