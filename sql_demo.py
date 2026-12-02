"""Runs the AquaFill presentation SQL (JOINs, subqueries, GROUP BY) against
Supabase READ-ONLY and writes the results to sql_output.txt."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'aquafill_project'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'aquafill_project.settings')
import django  # noqa: E402
django.setup()
from django.db import connection  # noqa: E402

QUERIES = [
    ("TABLES_AND_ROWCOUNTS", """
SELECT relname AS table_name, n_live_tup AS approx_rows
FROM pg_stat_user_tables WHERE schemaname = 'public' ORDER BY relname;"""),
    ("FOREIGN_KEYS", """
SELECT tc.table_name, kcu.column_name, ccu.table_name AS references_table, ccu.column_name AS references_column
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name = tc.constraint_name AND ccu.table_schema = tc.table_schema
WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public'
  AND tc.table_name IN ('authentication_profile','user_profile_userprofile','user_settings_usersettings','home_refillreport')
ORDER BY tc.table_name;"""),
    ("COLUMNS", """
SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name IN ('auth_user','authentication_profile','user_profile_userprofile','user_settings_usersettings','home_waterstation','home_refillreport')
ORDER BY table_name, ordinal_position;"""),
    ("Q1_USERS_AND_ADMIN", """
SELECT id, username, email, is_staff, is_superuser, is_active
FROM auth_user
ORDER BY id;"""),
    ("Q2_INNER_JOIN_USER_ROLE", """
SELECT u.id, u.username, p.institutional_email, p.role, u.is_superuser
FROM auth_user u
INNER JOIN authentication_profile p ON p.user_id = u.id
ORDER BY u.id;"""),
    ("Q3_FULL_USER_PROFILE_4_TABLE_JOIN", """
SELECT u.username, p.role, d.department, d.student_id,
       d.water_consumed_today_ml || ' / ' || d.daily_water_target_ml || ' ml' AS hydration,
       s.low_water_notifications, s.dark_mode_preference
FROM auth_user u
INNER JOIN authentication_profile      p ON p.user_id = u.id
INNER JOIN user_profile_userprofile    d ON d.user_id = u.id
INNER JOIN user_settings_usersettings  s ON s.user_id = u.id
ORDER BY u.id;"""),
    ("Q4_STATIONS", """
SELECT id, name, building, floor, status, current_level_percentage AS level_pct,
       temperature_celsius AS temp_c, capacity_liters
FROM home_waterstation
ORDER BY building, name;"""),
    ("Q5_INNER_JOIN_REPORTS_3_TABLES", """
SELECT r.id AS report_id, s.name AS station, s.building, u.username AS reported_by,
       r.issue_type, r.status, to_char(r.created_at AT TIME ZONE 'Asia/Manila', 'YYYY-MM-DD HH24:MI') AS created
FROM home_refillreport r
INNER JOIN home_waterstation s ON s.id = r.station_id
INNER JOIN auth_user u         ON u.id = r.reported_by_id
ORDER BY r.created_at DESC;"""),
    ("Q6_LEFT_JOIN_STATIONS_REPORT_COUNT", """
SELECT s.name AS station, s.status, s.current_level_percentage AS level_pct,
       COUNT(r.id) AS total_reports
FROM home_waterstation s
LEFT JOIN home_refillreport r ON r.station_id = s.id
GROUP BY s.id, s.name, s.status, s.current_level_percentage
ORDER BY total_reports DESC, s.name;"""),
    ("Q7_GROUP_BY_BUILDING", """
SELECT building, COUNT(*) AS stations,
       ROUND(AVG(current_level_percentage), 1) AS avg_level_pct,
       SUM(total_dispensed_liters) AS liters_dispensed
FROM home_waterstation
GROUP BY building
ORDER BY building;"""),
    ("Q8_SUBQUERY_BELOW_AVERAGE", """
SELECT name, building, current_level_percentage AS level_pct
FROM home_waterstation
WHERE current_level_percentage < (SELECT AVG(current_level_percentage) FROM home_waterstation)
ORDER BY level_pct;"""),
    ("Q9_EXISTS_USERS_WHO_REPORTED", """
SELECT u.username
FROM auth_user u
WHERE EXISTS (SELECT 1 FROM home_refillreport r WHERE r.reported_by_id = u.id);"""),
    ("Q10_NOT_EXISTS_STATIONS_NO_REPORTS", """
SELECT s.name, s.building
FROM home_waterstation s
WHERE NOT EXISTS (SELECT 1 FROM home_refillreport r WHERE r.station_id = s.id)
ORDER BY s.name;"""),
]


def fmt(cols, rows):
    data = [[str(c) for c in cols]] + [["NULL" if v is None else str(v) for v in r] for r in rows]
    w = [max(len(row[i]) for row in data) for i in range(len(cols))]
    out = [" | ".join(v.ljust(w[i]) for i, v in enumerate(data[0])), "-+-".join("-" * x for x in w)]
    out += [" | ".join(v.ljust(w[i]) for i, v in enumerate(r)) for r in data[1:]]
    return "\n".join(out)


with connection.cursor() as c:
    c.execute("SET TRANSACTION READ ONLY")
    print("DATABASE:", connection.vendor, connection.settings_dict["HOST"])
    for name, sql in QUERIES:
        print(f"\n===== {name}\n{sql.strip()}\n")
        try:
            c.execute(sql)
            cols = [d[0] for d in c.description]
            rows = c.fetchall()
            print(fmt(cols, rows))
            print(f"({len(rows)} rows)")
        except Exception as e:  # keep going so one bad query doesn't hide the rest
            print("ERROR:", e)
            connection.rollback()
            c.execute("SET TRANSACTION READ ONLY")
print("\n===== DONE")
