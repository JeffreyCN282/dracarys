-- Dracarys Database Schema

-- Brand profile
CREATE TABLE IF NOT EXISTS brand (
    id INTEGER PRIMARY KEY DEFAULT 1,
    name TEXT,
    description TEXT,
    voice_attributes TEXT,  -- JSON: {"tone": "casual", "keywords": [...]}
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Connected social platforms
CREATE TABLE IF NOT EXISTS platforms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,  -- x, linkedin, instagram, tiktok
    credentials TEXT NOT NULL,  -- encrypted JSON
    is_active BOOLEAN DEFAULT 1,
    connected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Post history
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,
    content TEXT NOT NULL,
    media_path TEXT,
    status TEXT DEFAULT 'draft',  -- draft, scheduled, posted, failed
    scheduled_for TIMESTAMP,
    posted_at TIMESTAMP,
    engagement_data TEXT,  -- JSON: {"likes": 0, "shares": 0, ...}
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- User preferences
CREATE TABLE IF NOT EXISTS preferences (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Media library
CREATE TABLE IF NOT EXISTS media (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_path TEXT NOT NULL,
    file_type TEXT NOT NULL,  -- image, video
    description TEXT,
    tags TEXT,  -- JSON array
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Conversation context (rolling window)
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL,  -- user, assistant
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
