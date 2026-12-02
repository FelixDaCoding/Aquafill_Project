# 💧 AquaFill

**Campus Water Dispenser Monitoring & Refill Dispatch for CIT-U**

AquaFill is a web app that shows the live status of every water dispenser on campus. Students and faculty can find a working dispenser before climbing the stairs and report empty or broken ones in seconds. Janitorial and facility staff then see what needs a refill and mark it done.

Built with **Django** and **Supabase (PostgreSQL)**.

---

## 🔑 Admin login

| Username | Password |
|---|---|
| `admin` | `admin12345` |

- Log in to the app at **`/login/`**. The Admin Portal is at **`/admin/`**.
- The `admin` account is the only one that can open the Admin Portal.
- `python manage.py seed_aquafill` creates this account and resets its password to `admin12345`.

> ⚠️ This is a demo password for school use. Change it before putting AquaFill online.

---

## ❓ Why CIT-U needs this

- Students climb to a dispenser only to find it **empty or warm**.
- Nobody knows **which dispensers are working right now**.
- Empty jugs are reported by word of mouth, so **refills come late**.
- There is **no record** of refills, repairs or which units break most.
- People buy bottled water instead, which means **extra cost and plastic waste**.

---

## ✨ Features

| Feature | What it does |
|---|---|
| **Login & registration** | Sign up with a username, institutional email (e.g. `name@cit.edu`), role and password. Duplicate institutional emails are rejected. |
| **Live dashboard** (`/home/`) | Readiness gauge, operational / low-supply / maintenance counts, building filters (NGE, GLE, RTL, SAL, Main), search, and tap-temperature filter. |
| **Report an issue** | Pick a station and an issue (Tank Empty, Chiller Not Cooling, Faucet Leaking, Filter Replacement, Other). A "Tank Empty" report automatically flags the station as **Low Supply**. |
| **Mark 100% Full** | Admin and Facility Staff can mark a station refilled. It goes back **Online at 100%** with a refill time. Students can't. |
| **Profile & hydration tracker** | Department, student ID, bio, daily water goal, and quick "log water" buttons. |
| **Settings** | Alerts, low-water notifications, dark mode, auto-refresh, hydration reminders, change password. |
| **Admin Portal** (`/admin/`) | Manage users, stations and reports, with bulk actions like *Mark 100% Full*, *Under Maintenance* and *Mark Resolved*. |

### User roles

| Role | Can do |
|---|---|
| **Student / Faculty** | View stations, report issues, track hydration |
| **Janitorial / Facility Staff** | Everything above, plus mark stations 100% full |
| **Admin** (superuser) | Everything, plus full control in the Admin Portal |

---

## 🛠️ Tech stack

- **Python 3.12** and **Django**: the web framework
- **Supabase**: hosted **PostgreSQL** database (the only database; there is no local fallback)
- **psycopg2**: PostgreSQL driver
- **dj-database-url** and **python-dotenv**: read the database connection from `.env`
- **HTML, CSS and JavaScript**: the templates

---

## 🗂️ Project structure

Each feature is its own Django app ("vertical slices"):

```
aquafill_project/
├── aquafill_project/   # settings.py, main urls.py
├── authentication/     # login, register, logout, campus role + institutional email
├── home/               # dashboard, water stations, reports, refill action
│   └── management/     # seed_aquafill and check_supabase commands
├── user_profile/       # profile page, edit profile, hydration log
├── user_settings/      # preferences and password change
├── templates/          # shared base layout
└── manage.py
```

| URL | Page |
|---|---|
| `/login/` · `/register/` · `/logout/` | Accounts |
| `/home/` | Live dashboard |
| `/home/report/` | Submit a report |
| `/home/refill/<id>/` | Mark a station 100% full |
| `/profile/` · `/profile/edit/` · `/profile/log-water/` | Profile and hydration |
| `/settings/` | Preferences and password |
| `/admin/` | Admin Portal |

---

## 🗄️ Database (Supabase PostgreSQL)

| Table | What it stores |
|---|---|
| `auth_user` | Accounts: username, email, password hash, `is_staff`, `is_superuser`. **Users and the admin live here.** |
| `authentication_profile` | Campus role + institutional email (1 : 1 with `auth_user`) |
| `user_profile_userprofile` | Department, student ID, bio, daily water target and intake (1 : 1) |
| `user_settings_usersettings` | Notification and dashboard preferences (1 : 1) |
| `home_waterstation` | **Station data**: name, building, floor, status, level %, temperature, capacity |
| `home_refillreport` | Reports: which station, which user reported it, issue type, status, timestamps |

### How the tables connect

```
authentication_profile.user_id    ─┐
user_profile_userprofile.user_id  ─┼─ 1:1 ─► auth_user.id
user_settings_usersettings.user_id ┘              ▲
                                                  │ 1:N
home_refillreport.reported_by_id ─────────────────┘
home_refillreport.station_id ──────── N:1 ─► home_waterstation.id
```

`home_refillreport` is the bridge between users and stations.

### Example: INNER JOIN, reports with their station and reporter

```sql
SELECT r.id, s.name AS station, u.username AS reported_by,
       r.issue_type, r.status
FROM home_refillreport r
INNER JOIN home_waterstation s ON s.id = r.station_id
INNER JOIN auth_user u         ON u.id = r.reported_by_id;
```

### Example: LEFT JOIN, every station with its number of reports

```sql
SELECT s.name, s.status, COUNT(r.id) AS total_reports
FROM home_waterstation s
LEFT JOIN home_refillreport r ON r.station_id = s.id
GROUP BY s.id, s.name, s.status
ORDER BY total_reports DESC;
```

---

## 🚀 How to run it

1. **Clone and install**
   ```bash
   git clone https://github.com/FelixDaCoding/Aquafill_Project.git
   cd Aquafill_Project/aquafill_project
   python -m venv venv
   venv\Scripts\activate          # Windows  (macOS/Linux: source venv/bin/activate)
   pip install -r requirements.txt
   ```

2. **Connect to Supabase**: copy `.env.example` to `.env` and paste your Supabase connection string:
   ```
   DATABASE_URL=postgresql://postgres:YOUR-PASSWORD@db.YOUR-PROJECT.supabase.co:5432/postgres
   ```
   You'll find it in Supabase under **Connect → Connection string**. Never commit `.env`; it's already in `.gitignore`.

3. **Create the tables and sample data**
   ```bash
   python manage.py migrate
   python manage.py seed_aquafill      # 9 campus stations + the admin account
   python manage.py check_supabase     # confirms you are connected to Supabase
   ```

4. **Start the site**
   ```bash
   python manage.py runserver
   ```
   Open **http://127.0.0.1:8000** and log in as `admin` / `admin12345`.

### Run the tests

```bash
python manage.py test home
```

23 tests cover login and registration, the dashboard, reports, refill permissions, profile, settings, the seed command and the Admin Portal.

---

## 👤 Author

**Felix** ([@FelixDaCoding](https://github.com/FelixDaCoding)) · Cebu Institute of Technology – University
