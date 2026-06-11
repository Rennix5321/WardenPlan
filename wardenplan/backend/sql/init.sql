-- WanderPlan Database Init / Migration Script
-- Safe to run multiple times (uses IF NOT EXISTS / IF EXISTS)

-- Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Add segment_mode column if missing (migration for existing databases)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='waypoints' AND column_name='segment_mode'
    ) THEN
        ALTER TABLE waypoints ADD COLUMN segment_mode VARCHAR(20);
    END IF;
END $$;

-- Add address column if missing
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='waypoints' AND column_name='address'
    ) THEN
        ALTER TABLE waypoints ADD COLUMN address TEXT;
    END IF;
END $$;

-- Add category column if missing
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='waypoints' AND column_name='category'
    ) THEN
        ALTER TABLE waypoints ADD COLUMN category VARCHAR(50);
    END IF;
END $$;

-- Add is_start / is_end if missing
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='waypoints' AND column_name='is_start'
    ) THEN
        ALTER TABLE waypoints ADD COLUMN is_start BOOLEAN DEFAULT FALSE;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name='waypoints' AND column_name='is_end'
    ) THEN
        ALTER TABLE waypoints ADD COLUMN is_end BOOLEAN DEFAULT FALSE;
    END IF;
END $$;

-- Indexes
CREATE INDEX IF NOT EXISTS idx_users_email        ON users(email);
CREATE INDEX IF NOT EXISTS idx_trips_owner        ON trips(owner_id);
CREATE INDEX IF NOT EXISTS idx_waypoints_trip     ON waypoints(trip_id);
CREATE INDEX IF NOT EXISTS idx_participants_trip  ON trip_participants(trip_id);
CREATE INDEX IF NOT EXISTS idx_participants_user  ON trip_participants(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_created      ON audit_logs(created_at DESC);

-- View: сводка путешествий
CREATE OR REPLACE VIEW trip_summary AS
SELECT
    t.id, t.name, t.owner_id, t.start_date, t.end_date, t.travel_mode,
    COUNT(DISTINCT w.id)  AS waypoint_count,
    COUNT(DISTINCT tp.id) AS participant_count,
    COALESCE(SUM(w.route_distance), 0) AS total_distance_m,
    COALESCE(SUM(w.route_duration),  0) AS total_duration_min
FROM trips t
LEFT JOIN waypoints w        ON w.trip_id = t.id
LEFT JOIN trip_participants tp ON tp.trip_id = t.id
WHERE t.is_archived = FALSE
GROUP BY t.id, t.name, t.owner_id, t.start_date, t.end_date, t.travel_mode;
