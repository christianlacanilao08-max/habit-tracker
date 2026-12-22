# Streaks — Habit Tracker

> *Small daily wins, tracked honestly. Tick a habit, grow a streak.*

A zero-dependency habit tracker with a Python `http.server` backend and a polished, responsive dark-mode frontend. Build streaks by consistently completing habits every day.

---

## ✨ Features

- **One-tap daily check-ins** — tick a habit to log today's completion and grow your streak
- **Streak tracking** — current streak (stays alive if today isn't logged yet but yesterday was) and best streak
- **Total completion counts** — see how many total days you've completed each habit
- **Last-7-days visual dots** — at-a-glance weekly rhythm with today highlighted
- **Live stats panel** — done today, best streak, and total habits
- **Instant toasts & inline hints** — clear feedback for every action
- **Responsive design** — mobile-first grid layout, glassmorphism UI, accessible keyboard navigation
- **Zero dependencies** — pure Python standard library backend, no pip installs required

---

## 🧰 Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | HTML5, CSS3, vanilla JavaScript (ES5-compatible) |
| Backend | Python 3.11 `http.server` + `ThreadingHTTPServer` |
| Persistence | JSON file (`habits.json`) with atomic writes |
| API | RESTful JSON endpoints |

---

## 📁 Project Structure

```
.
├── app.py          # Python HTTP server + API logic
├── index.html      # App shell / markup
├── style.css       # Dark glassmorphism theme
├── app.js          # Frontend logic (fetch, render, streaks)
├── habits.json     # Persisted data store
├── screenshots/    # UI verification captures
├── README.md       # This file
└── .gitignore      # Git ignore rules
```

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.8+** (tested on 3.11)
- No external packages needed

### Run it

```bash
# From the project root
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

You can override the host/port via environment variables:

```bash
HOST=0.0.0.0 PORT=8080 python app.py
```

Suppress request logging:

```bash
HABITS_QUIET=1 python app.py
```

---

## 📡 API Reference

All endpoints return JSON. CORS headers are enabled for cross-origin access.

### Health check

```http
GET /api/health
```

**200** — server is alive:

```json
{ "status": "ok", "today": "2026-12-22" }
```

### List habits

```http
GET /api/habits
```

**200** — returns all habits with derived stats:

```json
{
  "habits": [
    {
      "id": "read20",
      "name": "Read 20 pages",
      "createdAt": "2024-01-01",
      "completions": ["2026-12-22"],
      "doneToday": true,
      "streak": 3,
      "total": 12,
      "last7": [
        { "date": "2026-12-16", "done": false },
        { "date": "2026-12-17", "done": true },
        { "date": "2026-12-18", "done": true },
        { "date": "2026-12-19", "done": true },
        { "date": "2026-12-20", "done": false },
        { "date": "2026-12-21", "done": false },
        { "date": "2026-12-22", "done": true }
      ]
    }
  ],
  "today": "2026-12-22"
}
```

### Create a habit

```http
POST /api/habits
Content-Type: application/json

{ "name": "Drink 8 glasses of water" }
```

| Status | Meaning |
|--------|---------|
| **201** | Created successfully |
| **400** | Missing/invalid name |
| **409** | Duplicate name or limit reached |

### Toggle today's completion

```http
POST /api/habits/<id>/toggle
Content-Type: application/json

{ }
```

Optionally pass a specific date:

```json
{ "date": "2026-12-20" }
```

| Status | Meaning |
|--------|---------|
| **200** | Toggled successfully |
| **400** | Invalid date format |
| **404** | Habit not found |

### Delete a habit

```http
DELETE /api/habits/<id>
```

| Status | Meaning |
|--------|---------|
| **200** | Deleted successfully |
| **404** | Habit not found |

---

## 🎨 Frontend Overview

### Stats Panel

Three live counters:

- **Done today** — completed habits / total habits
- **Best streak** — highest current streak across all habits
- **Habits** — total number of habits tracked

### Habit Cards

Each card shows:

- A circular check button (toggles today's completion)
- Habit name
- Current streak (consecutive days)
- Total completions
- Last-7-days dot grid (today outlined)
- A delete button

### Streak Logic

A streak is **consecutive days ending today** (or ending yesterday if today isn't logged yet). Missing a day without catching up resets the streak to 0.

---

## 📸 Screenshots

| Desktop | Mobile |
|---------|--------|
| ![Desktop](screenshots/index-1280x800-20261222-223126.png) | ![Mobile](screenshots/index-390x844-20261222-212709.png) |

---

## 🔒 Data & Security

- **Atomic writes** — uses temp-file + rename to prevent JSON corruption
- **Input sanitization** — names trimmed, whitespace-collapsed, max 80 chars
- **Duplication prevention** — case-insensitive name checks
- **Limit enforcement** — max 200 habits per store
- **Thread-safe** — uses `threading.RLock` around all reads/writes

---

## ⚙️ Development

### How the API works

The backend uses Python's built-in `http.server` and regex route matching:

```python
GET    /api/habits
POST   /api/habits
POST   /api/habits/{id}/toggle
DELETE /api/habits/{id}
GET    /api/health
```

Static assets (HTML/CSS/JS) are served directly from the workspace root.

### Extending

1. Add a route in the relevant `do_GET`, `do_POST`, or `do_DELETE` handler in `app.py`
2. Add a domain function (e.g., `api_rename`) in the API handlers section
3. Wire up the frontend call in `app.js`
4. Test with the built-in server running

---

## 🧪 Testing

There's no formal test suite yet, but you can verify endpoints manually:

```bash
# Health check
curl http://127.0.0.1:5000/api/health

# List habits
curl http://127.0.0.1:5000/api/habits

# Create a habit
curl -X POST http://127.0.0.1:5000/api/habits \
  -H "Content-Type: application/json" \
  -d '{"name":"Stretch for 5 minutes"}'
```

---

## 📄 License

MIT © 2024 Christian Lacanilao. Free to use, modify, and share.
