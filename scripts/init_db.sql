CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    status INTEGER DEFAULT 0,
    first_name TEXT,
    last_name TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- status: 1 - администратор, 0 - обычный пользователь
INSERT INTO users (email, password, status, first_name, last_name) VALUES
    ('admin@mail.com', 'adminadmin', 1, 'admin', 'admin'),
    ('user@mail.com',  'useruser',   0, 'user',  'user')
ON CONFLICT (email) DO NOTHING;
