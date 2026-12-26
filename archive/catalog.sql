-- Only fields already public on anonymous song pages and aggregate favorites.
-- Keep unassigned stations in the general catalog. Never read account data.
BEGIN READ ONLY;
SET LOCAL statement_timeout = '15s';
SELECT json_agg(json_build_object(
    'id', id, 'name', name, 'station', station,
    'audio_url', audio_url, 'image_url', image_url, 'image_large_url', image_large_url,
    'favorite_count', COALESCE(favorite_count, 0)
) ORDER BY created_at DESC, id DESC)
FROM public.songs
WHERE status = 'complete';
COMMIT;
