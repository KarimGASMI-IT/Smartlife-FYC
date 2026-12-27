-- SmartLife-FYC — Jeu de données pédagogique
-- Aucun utilisateur réel.
-- Les dates sont relatives à l'initialisation du LAB.

BEGIN;

-- 1 000 utilisateurs, dont 40 comptes inactifs.

INSERT INTO users (
    id,
    email,
    full_name,
    date_of_birth,
    last_login_ip,
    heart_rate_avg,
    sleep_score,
    created_at,
    last_activity_at
)
SELECT
    4820 + i,
    CASE
        WHEN i = 1 THEN 'j.martin@example.com'
        ELSE 'user' || (4820 + i) || '@example.com'
    END,
    CASE
        WHEN i = 1 THEN 'Julie Martin'
        ELSE 'Utilisateur fictif ' || i
    END,
    CASE
        WHEN i = 1 THEN DATE '1990-04-12'
        ELSE DATE '1970-01-01' + ((i * 17) % 12000)
    END,
    ('192.0.2.' || (1 + i % 254))::inet,
    CASE WHEN i = 1 THEN 68 ELSE 55 + i % 35 END,
    CASE WHEN i = 1 THEN 82 ELSE 50 + i % 50 END,
    now() - interval '36 months',
    CASE
        WHEN i > 960 THEN now() - interval '25 months'
        ELSE now() - interval '1 hour'
    END
FROM generate_series(1, 1000) AS s(i);

-- 6 720 événements récents : 960 utilisateurs × 7 jours.

INSERT INTO activity_events (
    user_id,
    steps,
    distance_km,
    calories,
    sleep_minutes,
    weight_kg,
    heart_rate_avg,
    sleep_score,
    created_at
)
SELECT
    4820 + u,
    3000 + (u * d * 13) % 12000,
    (3000 + (u * d * 13) % 12000) * 0.00075,
    150 + (u * d) % 600,
    300 + (u * d) % 240,
    55 + (u % 400) / 10.0,
    55 + (u * d) % 35,
    50 + (u * d) % 50,
    now() - d * interval '1 day'
FROM generate_series(1, 960) AS users(u)
CROSS JOIN generate_series(1, 7) AS days(d);

-- 6 800 événements anciens pour le TP sur la rétention.

INSERT INTO activity_events (
    user_id,
    steps,
    distance_km,
    calories,
    sleep_minutes,
    weight_kg,
    heart_rate_avg,
    sleep_score,
    created_at
)
SELECT
    4821 + (i % 1000),
    1000 + (i * 13) % 14000,
    (1000 + (i * 13) % 14000) * 0.00075,
    100 + i % 700,
    300 + i % 240,
    55 + (i % 400) / 10.0,
    55 + i % 35,
    50 + i % 50,
    CASE
        WHEN i % 1000 >= 960
        THEN now() - interval '30 months'
                   - (i % 90) * interval '1 day'
        ELSE now() - interval '14 months'
                   - (i % 90) * interval '1 day'
    END
FROM generate_series(1, 6800) AS events(i);

COMMIT;
