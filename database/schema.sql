-- ApexGrid Database Schema (PostgreSQL)

CREATE TABLE IF NOT EXISTS users (
    id              SERIAL PRIMARY KEY,
    username        VARCHAR(50)  UNIQUE NOT NULL,
    email           VARCHAR(255) UNIQUE NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    role            VARCHAR(20)  NOT NULL DEFAULT 'user', -- user, moderator, admin
    is_banned       BOOLEAN      NOT NULL DEFAULT FALSE,
    avatar_url      TEXT,
    favorite_driver VARCHAR(10),
    favorite_team   VARCHAR(50),
    reputation      INTEGER      NOT NULL DEFAULT 0,
    rank            VARCHAR(20)  NOT NULL DEFAULT 'Rookie',
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS teams (
    id          SERIAL PRIMARY KEY,
    slug        VARCHAR(50)  UNIQUE NOT NULL,
    name        VARCHAR(100) NOT NULL,
    color       VARCHAR(20)  NOT NULL DEFAULT '#e10600',
    emoji       VARCHAR(16)  NOT NULL DEFAULT '🏎️',
    description TEXT         NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS team_memberships (
    id        SERIAL PRIMARY KEY,
    team_id   INTEGER     NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
    user_id   INTEGER     NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(team_id, user_id)
);

CREATE TABLE IF NOT EXISTS posts (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER     NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title       TEXT        NOT NULL,
    body        TEXT,
    tag         VARCHAR(50),
    team_tag    VARCHAR(50),
    race_tag    VARCHAR(100),
    upvotes     INTEGER     NOT NULL DEFAULT 0,
    is_hot      BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS post_upvotes (
    id         SERIAL PRIMARY KEY,
    post_id    INTEGER     NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    user_id    INTEGER     NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(post_id, user_id)
);

CREATE TABLE IF NOT EXISTS post_reactions (
    id      SERIAL PRIMARY KEY,
    post_id INTEGER     NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    user_id INTEGER     NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type    VARCHAR(20) NOT NULL,
    UNIQUE(post_id, user_id)
);

CREATE TABLE IF NOT EXISTS comments (
    id         SERIAL PRIMARY KEY,
    post_id    INTEGER     NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    user_id    INTEGER     NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body       TEXT        NOT NULL,
    parent_id  INTEGER     REFERENCES comments(id) ON DELETE SET NULL,
    upvotes    INTEGER     NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS prediction_contests (
    id         SERIAL PRIMARY KEY,
    race_name  VARCHAR(100) NOT NULL,
    season     INTEGER      NOT NULL,
    round      INTEGER      NOT NULL,
    closes_at  TIMESTAMPTZ  NOT NULL,
    status     VARCHAR(20)  NOT NULL DEFAULT 'open',
    created_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    UNIQUE(season, round)
);

CREATE TABLE IF NOT EXISTS predictions (
    id            SERIAL PRIMARY KEY,
    contest_id    INTEGER     NOT NULL REFERENCES prediction_contests(id) ON DELETE CASCADE,
    user_id       INTEGER     NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    pole_position VARCHAR(10),
    race_winner   VARCHAR(10),
    fastest_lap   VARCHAR(10),
    p2            VARCHAR(10),
    p3            VARCHAR(10),
    points_earned INTEGER     NOT NULL DEFAULT 0,
    is_scored     BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(contest_id, user_id)
);

CREATE TABLE IF NOT EXISTS prediction_leaderboard (
    id         SERIAL PRIMARY KEY,
    user_id    INTEGER     NOT NULL REFERENCES users(id) ON DELETE CASCADE UNIQUE,
    total_pts  INTEGER     NOT NULL DEFAULT 0,
    correct    INTEGER     NOT NULL DEFAULT 0,
    season     INTEGER     NOT NULL DEFAULT 2026,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS room_messages (
    id         SERIAL PRIMARY KEY,
    room_id    VARCHAR(64) NOT NULL,
    user_id    INTEGER     REFERENCES users(id) ON DELETE SET NULL,
    username   VARCHAR(50) NOT NULL,
    msg_type   VARCHAR(20) NOT NULL DEFAULT 'message',
    text       TEXT        NOT NULL,
    is_deleted BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS api_cache (
    cache_key    VARCHAR(255) PRIMARY KEY,
    payload_json TEXT         NOT NULL,
    expires_at   TIMESTAMPTZ  NOT NULL,
    updated_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_posts_created         ON posts(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_posts_upvotes         ON posts(upvotes DESC);
CREATE INDEX IF NOT EXISTS idx_posts_race_tag        ON posts(race_tag);
CREATE INDEX IF NOT EXISTS idx_posts_team_tag        ON posts(team_tag);
CREATE INDEX IF NOT EXISTS idx_predictions_contest   ON predictions(contest_id);
CREATE INDEX IF NOT EXISTS idx_room_messages_room_ts ON room_messages(room_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_api_cache_expires     ON api_cache(expires_at);
