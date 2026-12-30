-- Analytics queries for the petition database (SQLite).
-- Schema: see app/database.py (petitions, status_history).
-- Each query answers one question an official dashboard would ask.

-- 1. Workload per department: total, still open, and average priority.
SELECT
    department,
    COUNT(*) AS total_petitions,
    SUM(CASE WHEN status NOT IN ('Resolved', 'Rejected') THEN 1 ELSE 0 END)
        AS open_petitions,
    ROUND(AVG(priority_score), 1) AS avg_priority_score
FROM petitions
GROUP BY department
ORDER BY open_petitions DESC, avg_priority_score DESC;

-- 2. Most urgent unresolved petitions first (the officer's work queue).
SELECT
    tracking_id,
    department,
    category,
    priority_label,
    priority_score,
    status,
    created_at
FROM petitions
WHERE status NOT IN ('Resolved', 'Rejected')
ORDER BY priority_score DESC, created_at ASC
LIMIT 20;

-- 3. Which problem categories are most common, and how severe are they?
SELECT
    category,
    COUNT(*) AS petitions,
    SUM(CASE WHEN priority_label IN ('P1', 'P2') THEN 1 ELSE 0 END)
        AS high_priority,
    ROUND(AVG(priority_score), 1) AS avg_priority_score,
    ROUND(AVG(confidence), 2) AS avg_classifier_confidence
FROM petitions
GROUP BY category
ORDER BY petitions DESC;

-- 4. Daily inflow for the last 30 days (trend for a dashboard chart).
SELECT
    DATE(created_at) AS day,
    COUNT(*) AS petitions_received
FROM petitions
WHERE created_at >= DATE('now', '-30 days')
GROUP BY day
ORDER BY day;

-- 5. Locations with repeated complaints (possible chronic problems).
SELECT
    location,
    COUNT(*) AS petitions,
    MAX(priority_score) AS highest_priority_score
FROM petitions
WHERE location IS NOT NULL AND TRIM(location) <> ''
GROUP BY location
HAVING COUNT(*) >= 3
ORDER BY petitions DESC, highest_priority_score DESC;

-- 6. How long resolved petitions took, by department (in days).
SELECT
    department,
    COUNT(*) AS resolved_petitions,
    ROUND(AVG(JULIANDAY(updated_at) - JULIANDAY(created_at)), 1)
        AS avg_days_to_resolve
FROM petitions
WHERE status = 'Resolved'
GROUP BY department
ORDER BY avg_days_to_resolve DESC;
