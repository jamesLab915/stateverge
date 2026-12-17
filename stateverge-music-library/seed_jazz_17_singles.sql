-- Jazz expansion: 17 additional public-domain songs, 1 prompt each (no v1/v2 pairs)

INSERT OR IGNORE INTO songs (title, composer, year, category, style, bpm_range, mood, public_domain, series) VALUES
('Yes Sir Thats My Baby', 'Donaldson', 1925, 'jazz', 'jazz-swing', '74-78', 'cheerful', 1, 'public_domain_classic'),
('Carolina in the Morning', 'Donaldson', 1922, 'jazz', 'jazz-ragtime', '70-74', 'nostalgic', 1, 'public_domain_classic'),
('The Sheik of Araby', 'Smith', 1921, 'jazz', 'jazz-exotic', '66-70', 'moody', 1, 'public_domain_classic'),
('Chinatown My Chinatown', 'Schwartz', 1917, 'jazz', 'jazz-ragtime', '78-82', 'lively', 1, 'public_domain_classic'),
('Darktown Strutters Ball', 'Smith', 1917, 'jazz', 'jazz-ragtime', '76-80', 'playful', 1, 'public_domain_classic'),
('I Aint Got Nobody', 'Williams', 1915, 'jazz', 'jazz-blues', '58-62', 'lonely', 1, 'public_domain_classic'),
('Wabash Blues', 'Muir Ringle', 1921, 'jazz', 'jazz-blues', '62-66', 'smoky', 1, 'public_domain_classic'),
('Jazz Me Blues', 'Delaney', 1921, 'jazz', 'jazz-blues', '64-68', 'groovy', 1, 'public_domain_classic'),
('Royal Garden Blues', 'Williams', 1919, 'jazz', 'jazz-hot', '74-78', 'energetic', 1, 'public_domain_classic'),
('Tiger Rag', 'LaRocca', 1917, 'jazz', 'jazz-dixieland', '86-90', 'frantic', 1, 'public_domain_classic'),
('When the Saints Go Marching In', 'Traditional', 1896, 'jazz', 'jazz-dixieland', '68-72', 'joyful', 1, 'public_domain_classic'),
('Careless Love', 'Traditional', 1880, 'jazz', 'jazz-ballad', '56-60', 'melancholic', 1, 'public_domain_classic'),
('Frankie and Johnny', 'Traditional', 1904, 'jazz', 'jazz-blues', '60-64', 'storytelling', 1, 'public_domain_classic'),
('Aint She Sweet', 'Ager', 1927, 'jazz', 'jazz-swing', '72-76', 'sweet', 1, 'public_domain_classic'),
('Bye Bye Blackbird', 'Henderson', 1926, 'jazz', 'jazz-ballad', '64-68', 'wistful', 1, 'public_domain_classic'),
('Someone to Watch Over Me', 'Gershwin', 1926, 'jazz', 'jazz-ballad', '56-60', 'tender', 1, 'public_domain_classic'),
('Indian Love Call', 'Friml', 1924, 'jazz', 'jazz-cinematic', '54-58', 'romantic', 1, 'public_domain_classic');

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_swing', 'Yes Sir Thats My Baby lo-fi swing jazz, ukulele and light piano, 76bpm, Governors Island picnic daytime, cheerful and breezy, brushed drums, vinyl warmth, instrumental', 76, 0
FROM songs WHERE title = 'Yes Sir Thats My Baby';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_ragtime', 'Carolina in the Morning ragtime lo-fi jazz, bright piano and upright bass, 72bpm, NYC skyline timelapse sunrise, nostalgic and warm, tape hiss, instrumental', 72, 0
FROM songs WHERE title = 'Carolina in the Morning';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_night', 'The Sheik of Araby exotic night jazz, oboe and sparse piano, 68bpm, Manhattan night drive neon, moody and cinematic, deep reverb, no vocals', 68, 0
FROM songs WHERE title = 'The Sheik of Araby';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_ragtime', 'Chinatown My Chinatown ragtime jazz, syncopated piano and clarinet, 80bpm, daytime Manhattan vintage street, lively and playful, warm analog, instrumental', 80, 0
FROM songs WHERE title = 'Chinatown My Chinatown';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_swing', 'Darktown Strutters Ball swing jazz, piano and muted trumpet, 78bpm, daytime Manhattan parade energy, playful and upbeat, vinyl crackle, instrumental', 78, 0
FROM songs WHERE title = 'Darktown Strutters Ball';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_blues', 'I Aint Got Nobody slow blues jazz, lonely trumpet and piano, 60bpm, rainy NYC street night, melancholic and intimate, tape hiss, no vocals', 60, 0
FROM songs WHERE title = 'I Aint Got Nobody';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_blues', 'Wabash Blues smoky blues jazz, tenor sax and piano trio, 64bpm, ferry harbor dusk, sultry and relaxed, vinyl warmth, instrumental', 64, 0
FROM songs WHERE title = 'Wabash Blues';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_groove', 'Jazz Me Blues groovy lo-fi jazz, walking bass and brushed snare, 66bpm, Brooklyn waterfront afternoon, cool and swinging, analog warmth, instrumental', 66, 0
FROM songs WHERE title = 'Jazz Me Blues';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_hot', 'Royal Garden Blues hot jazz, brass and stride piano, 76bpm, Hoboken Hudson waterfront, energetic and bold, vintage recording feel, instrumental', 76, 0
FROM songs WHERE title = 'Royal Garden Blues';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_dixie', 'Tiger Rag dixieland jazz, banjo and clarinet frenzy, 88bpm, daytime Manhattan bustle, frantic and joyful, lo-fi grit, instrumental', 88, 0
FROM songs WHERE title = 'Tiger Rag';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_brass', 'When the Saints Go Marching In dixieland brass jazz, tuba and trumpet march, 70bpm, ferry harbor golden hour, joyful and triumphant, no vocals', 70, 0
FROM songs WHERE title = 'When the Saints Go Marching In';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_ballad', 'Careless Love slow jazz ballad, solo piano and soft bass, 58bpm, Brooklyn waterfront fog, melancholic and tender, tape hiss, instrumental', 58, 0
FROM songs WHERE title = 'Careless Love';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_blues', 'Frankie and Johnny blues storytelling jazz, acoustic guitar and harmonica, 62bpm, rainy street lamplit night, mournful and cinematic, instrumental', 62, 0
FROM songs WHERE title = 'Frankie and Johnny';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_swing', 'Aint She Sweet sweet swing jazz, ukulele and light piano, 74bpm, Governors Island breeze, charming and relaxed, vinyl warmth, instrumental', 74, 0
FROM songs WHERE title = 'Aint She Sweet';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_ballad', 'Bye Bye Blackbird wistful jazz ballad, muted trumpet and piano, 66bpm, Hoboken Hudson sunset, nostalgic and soft, deep reverb, instrumental', 66, 0
FROM songs WHERE title = 'Bye Bye Blackbird';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_ballad', 'Someone to Watch Over Me tender jazz ballad, solo piano and strings pad, 58bpm, skyline timelapse night, romantic and calm, lo-fi warmth, instrumental', 58, 0
FROM songs WHERE title = 'Someone to Watch Over Me';

INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals)
SELECT id, 'version_1_cinematic', 'Indian Love Call cinematic jazz, flute and harp over soft piano, 56bpm, ferry harbor mist morning, romantic and dreamy, ambient reverb, instrumental', 56, 0
FROM songs WHERE title = 'Indian Love Call';

INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Yes Sir Thats My Baby' AND sc.scene_key='governors_island';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Carolina in the Morning' AND sc.scene_key='skyline_timelapse';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='The Sheik of Araby' AND sc.scene_key='night_driving';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Chinatown My Chinatown' AND sc.scene_key='daytime_manhattan';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Darktown Strutters Ball' AND sc.scene_key='daytime_manhattan';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='I Aint Got Nobody' AND sc.scene_key='rainy_street';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Wabash Blues' AND sc.scene_key='ferry_harbor';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Jazz Me Blues' AND sc.scene_key='brooklyn_waterfront';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Royal Garden Blues' AND sc.scene_key='hoboken_hudson';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Tiger Rag' AND sc.scene_key='daytime_manhattan';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='When the Saints Go Marching In' AND sc.scene_key='ferry_harbor';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Careless Love' AND sc.scene_key='brooklyn_waterfront';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Frankie and Johnny' AND sc.scene_key='rainy_street';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Aint She Sweet' AND sc.scene_key='governors_island';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Bye Bye Blackbird' AND sc.scene_key='hoboken_hudson';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Someone to Watch Over Me' AND sc.scene_key='skyline_timelapse';
INSERT OR IGNORE INTO song_scenes (song_id, scene_id, priority) SELECT s.id, sc.id, 1 FROM songs s, scenes sc WHERE s.title='Indian Love Call' AND sc.scene_key='ferry_harbor';
