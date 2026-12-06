CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS restaurants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    google_place_id TEXT UNIQUE,
    overture_id TEXT,
    name TEXT NOT NULL,
    town_name TEXT,
    state_name TEXT NOT NULL DEFAULT 'Karnataka',
    h3_r7 TEXT NOT NULL,
    location GEOGRAPHY(Point, 4326) NOT NULL,

    -- AuraRoute uniqueness attributes
    signature_dish TEXT NOT NULL,
    uniqueness_summary TEXT NOT NULL,
    uniqueness_tags TEXT[] NOT NULL DEFAULT '{}',
    avg_stop_minutes INT NOT NULL DEFAULT 45 CHECK (avg_stop_minutes > 0),

    -- Cold-start AI score (used until user_review_count > 5)
    llm_score NUMERIC(2, 1) NOT NULL CHECK (llm_score BETWEEN 1.0 AND 5.0),
    llm_confidence NUMERIC(3, 2) NOT NULL DEFAULT 0.80 CHECK (llm_confidence BETWEEN 0.00 AND 1.00),

    -- Community rating aggregates
    user_review_count INT NOT NULL DEFAULT 0 CHECK (user_review_count >= 0),
    user_rating_sum INT NOT NULL DEFAULT 0 CHECK (user_rating_sum >= 0),

    -- Operational verification metadata
    is_operational BOOLEAN NOT NULL DEFAULT TRUE,
    needs_reverification BOOLEAN NOT NULL DEFAULT FALSE,
    last_verified_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_restaurants_location_gist
    ON restaurants USING GIST (location);

CREATE INDEX IF NOT EXISTS idx_restaurants_h3_r7
    ON restaurants (h3_r7);

CREATE INDEX IF NOT EXISTS idx_restaurants_active_operational
    ON restaurants (is_operational)
    WHERE is_operational = TRUE;

CREATE INDEX IF NOT EXISTS idx_restaurants_tags_gin
    ON restaurants USING GIN (uniqueness_tags);

CREATE TABLE IF NOT EXISTS stop_reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    restaurant_id UUID NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    user_id UUID NOT NULL,
    rating INT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    dish_verified BOOLEAN NOT NULL DEFAULT TRUE,
    comment TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_stop_reviews_restaurant_user UNIQUE (restaurant_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_stop_reviews_restaurant_id
    ON stop_reviews (restaurant_id);

CREATE OR REPLACE FUNCTION sync_restaurant_rating_stats()
RETURNS TRIGGER AS $$
DECLARE
    target_restaurant_id UUID;
    new_count INT;
    new_avg NUMERIC;
BEGIN
    target_restaurant_id := COALESCE(NEW.restaurant_id, OLD.restaurant_id);

    IF TG_OP = 'INSERT' THEN
        UPDATE restaurants
        SET user_review_count = user_review_count + 1,
            user_rating_sum = user_rating_sum + NEW.rating,
            updated_at = NOW()
        WHERE id = NEW.restaurant_id;
    ELSIF TG_OP = 'UPDATE' THEN
        UPDATE restaurants
        SET user_rating_sum = user_rating_sum - OLD.rating + NEW.rating,
            updated_at = NOW()
        WHERE id = NEW.restaurant_id;
    ELSIF TG_OP = 'DELETE' THEN
        UPDATE restaurants
        SET user_review_count = GREATEST(user_review_count - 1, 0),
            user_rating_sum = GREATEST(user_rating_sum - OLD.rating, 0),
            updated_at = NOW()
        WHERE id = OLD.restaurant_id;
    END IF;

    SELECT user_review_count,
           CASE WHEN user_review_count > 0
                THEN user_rating_sum::NUMERIC / user_review_count
                ELSE NULL
           END
    INTO new_count, new_avg
    FROM restaurants
    WHERE id = target_restaurant_id;

    IF new_count BETWEEN 3 AND 5 AND new_avg IS NOT NULL AND new_avg < 2.5 THEN
        UPDATE restaurants
        SET needs_reverification = TRUE
        WHERE id = target_restaurant_id;
    END IF;

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_sync_restaurant_rating_stats ON stop_reviews;

CREATE TRIGGER trg_sync_restaurant_rating_stats
AFTER INSERT OR UPDATE OR DELETE ON stop_reviews
FOR EACH ROW EXECUTE FUNCTION sync_restaurant_rating_stats();