-- Deep Sleep 钢琴 — 8 首种子（felt piano · 45-55bpm · 无旋律/打击乐/动态突变）
-- 运行: sqlite3 stateverge-music-library/data/music_library.db < stateverge-music-library/seed_sleep.sql

INSERT OR IGNORE INTO songs (title, composer, year, category, style, bpm_range, mood, public_domain, series) VALUES
('Sleep Piano - Pure Felt',    'Original', 2026, 'sleep', 'sleep-piano',   '48-52', 'calm', 1, 'deep_sleep_piano'),
('Sleep Piano - Muted Warmth', 'Original', 2026, 'sleep', 'sleep-piano',   '46-50', 'calm', 1, 'deep_sleep_piano'),
('Sleep Piano - Soft Pad',     'Original', 2026, 'sleep', 'sleep-ambient', '50-54', 'calm', 1, 'deep_sleep_piano'),
('Sleep Piano - Rain',         'Original', 2026, 'sleep', 'sleep-nature',  '48-52', 'calm', 1, 'deep_sleep_piano'),
('Sleep Piano - Night',        'Original', 2026, 'sleep', 'sleep-nature',  '46-50', 'calm', 1, 'deep_sleep_piano'),
('Sleep Piano - Ocean',        'Original', 2026, 'sleep', 'sleep-nature',  '48-52', 'calm', 1, 'deep_sleep_piano'),
('Sleep Piano - Fireplace',    'Original', 2026, 'sleep', 'sleep-nature',  '46-50', 'cozy', 1, 'deep_sleep_piano'),
('Sleep Piano - Distant Wind', 'Original', 2026, 'sleep', 'sleep-ambient', '44-48', 'calm', 1, 'deep_sleep_piano');

-- 对应 prompt（v1）
INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'v1', 'Solo piano for deep sleep, extremely slow and sparse, 50bpm, soft felt piano with long pauses between notes, gentle reverb tail, no melody progression, floating and weightless, pianissimo dynamics, no percussion, no buildup, calm and unchanging', 50, 0 FROM songs WHERE title = 'Sleep Piano - Pure Felt';
INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'v1', 'Deep sleep felt piano, muted hammers, 48bpm, soft and intimate, warm low reverb, slow descending notes, no rhythm, no climax, dreamy and distant, recorded close and quiet, tape warmth, instrumental only', 48, 0 FROM songs WHERE title = 'Sleep Piano - Muted Warmth';
INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'v1', 'Ambient sleep piano with soft pad underneath, 52bpm, slow sustained piano notes, warm analog drone in background, deep reverb, no melodic hooks, no drums, gentle and continuous, meditative and still, fade in fade out, instrumental', 52, 0 FROM songs WHERE title = 'Sleep Piano - Soft Pad';
INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'v1', 'Deep sleep piano with soft rain, 50bpm, sparse felt piano notes, gentle steady rainfall ambience, distant thunder very soft, long reverb, no melody, no rhythm, calming and continuous, perfect for sleep, instrumental', 50, 0 FROM songs WHERE title = 'Sleep Piano - Rain';
INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'v1', 'Sleep piano with night ambience, 48bpm, slow muted piano, soft crickets and distant wind, warm low pad, deep reverb, no buildup, peaceful and unchanging, floating dreamlike texture, instrumental only', 48, 0 FROM songs WHERE title = 'Sleep Piano - Night';
INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'v1', 'Deep sleep piano with ocean waves, 50bpm, gentle felt piano, slow rolling waves ambience, soft and distant, long reverb tail, no melodic progression, breathing rhythm of the sea, calm and endless, instrumental', 50, 0 FROM songs WHERE title = 'Sleep Piano - Ocean';
INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'v1', 'Sleep piano with fireplace, 48bpm, soft felt piano, crackling fire ambience, warm and cozy, deep reverb, no rhythm no climax, intimate and still, winter night feeling, instrumental', 48, 0 FROM songs WHERE title = 'Sleep Piano - Fireplace';
INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'v1', 'Deep sleep piano with distant wind, 46bpm, sparse muted piano notes, soft wind ambience, vast and empty space, cathedral reverb, no melody, weightless and floating, endless calm, instrumental', 46, 0 FROM songs WHERE title = 'Sleep Piano - Distant Wind';
