-- Jazz: keep only version_1 per song (drop version_2 pairs on original 12 tracks)

DELETE FROM prompts
WHERE id IN (
  SELECT p.id
  FROM prompts p
  JOIN songs s ON s.id = p.song_id
  WHERE s.category = 'jazz'
    AND s.series = 'public_domain_classic'
    AND p.version_key LIKE 'version_2%'
);
