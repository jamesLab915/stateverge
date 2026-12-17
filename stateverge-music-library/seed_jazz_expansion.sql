-- Jazz expansion: 3 songs x 1 version each (single prompt only)

INSERT OR IGNORE INTO songs (title, composer, year, category, style, bpm_range, mood, public_domain, series)
VALUES ('When Youre Smiling', 'Fisher', 1928, 'jazz', 'jazz-swing', '74-78', 'joyful', 1, 'public_domain_classic');

INSERT OR IGNORE INTO songs (title, composer, year, category, style, bpm_range, mood, public_domain, series)
VALUES ('Sweet Georgia Brown', 'Bernie Pinkard', 1925, 'jazz', 'jazz-ragtime', '70-78', 'energetic', 1, 'public_domain_classic');

INSERT OR IGNORE INTO songs (title, composer, year, category, style, bpm_range, mood, public_domain, series)
VALUES ('St James Infirmary', 'Primrose', 1928, 'jazz', 'jazz-blues', '54-60', 'somber', 1, 'public_domain_classic');

UPDATE songs SET series = 'public_domain_classic'
WHERE title IN ('When Youre Smiling', 'Sweet Georgia Brown', 'St James Infirmary');

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_swing', 'When Youre Smiling lo-fi swing jazz, bright piano and light brass stabs, 76bpm, Governors Island open sky daytime, joyful and breezy, brushed drums, vinyl warmth, instrumental only', 76, 0
FROM songs WHERE title = 'When Youre Smiling';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_ragtime', 'Sweet Georgia Brown ragtime lo-fi jazz, syncopated piano and brushed snare, 78bpm, daytime Manhattan vintage street, energetic and playful, warm analog, instrumental', 78, 0
FROM songs WHERE title = 'Sweet Georgia Brown';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_blues_ambient', 'St James Infirmary ambient blues jazz, mournful trumpet and sparse piano, 58bpm, Staten Island Ferry harbor fog, somber and cinematic, deep reverb, instrumental', 58, 0
FROM songs WHERE title = 'St James Infirmary';

INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority)
SELECT s.id, sc.id, 1 FROM songs s, scenes sc
WHERE s.title = 'When Youre Smiling' AND sc.scene_key = 'governors_island';

INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority)
SELECT s.id, sc.id, 1 FROM songs s, scenes sc
WHERE s.title = 'Sweet Georgia Brown' AND sc.scene_key = 'daytime_manhattan';

INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority)
SELECT s.id, sc.id, 1 FROM songs s, scenes sc
WHERE s.title = 'St James Infirmary' AND sc.scene_key = 'ferry_harbor';
