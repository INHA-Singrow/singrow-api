BEGIN;

INSERT INTO songs (
    id,
    title,
    artist,
    youtube_url,
    duration_sec,
    guide_npz_path,
    genre,
    cover_image_url,
    youtube_video_id,
    created_at,
    updated_at
) VALUES
    (302, '(Demo)사건의 지평선', '윤하', 'https://youtu.be/mnpQsM-tqQU?list=RDmnpQsM-tqQU&t=78&end=88', 10, 'guides/302.npz', 'demo', 'https://img.youtube.com/vi/mnpQsM-tqQU/hqdefault.jpg', 'mnpQsM-tqQU', NOW(), NOW()),
    (303, '(Demo)너랑 나', 'IU(아이유)', 'https://youtu.be/-CmHCyXZZUY?list=RD-CmHCyXZZUY&t=58&end=78', 20, 'guides/303.npz', 'demo', 'https://img.youtube.com/vi/-CmHCyXZZUY/hqdefault.jpg', '-CmHCyXZZUY', NOW(), NOW()),
    (304, '(Demo)Tears', '소찬휘', 'https://youtu.be/H9LXmjxuveA?list=PLcsfMW63TYGhObbghQJ6CH8shpri_hiRK&t=200&end=219', 19, 'guides/304.npz', 'demo', 'https://img.youtube.com/vi/H9LXmjxuveA/hqdefault.jpg', 'H9LXmjxuveA', NOW(), NOW()),
    (305, '(Demo)모든 날, 모든 순간', '폴킴', 'https://youtu.be/nq0BYGyH2Do?list=RDnq0BYGyH2Do&t=56&end=83', 27, 'guides/305.npz', 'demo', 'https://img.youtube.com/vi/nq0BYGyH2Do/hqdefault.jpg', 'nq0BYGyH2Do', NOW(), NOW()),
    (306, '(Demo)서쪽 하늘', '이승철', 'https://youtu.be/R05FtOb5Hz8?list=RDR05FtOb5Hz8&t=74&end=92', 18, 'guides/306.npz', 'demo', 'https://img.youtube.com/vi/R05FtOb5Hz8/hqdefault.jpg', 'R05FtOb5Hz8', NOW(), NOW()),
    (307, '(Demo)너를 위해', '임재범', 'https://youtu.be/SgmJ5Yk89-0?list=RDSgmJ5Yk89-0&t=95&end=121', 26, 'guides/307.npz', 'demo', 'https://img.youtube.com/vi/SgmJ5Yk89-0/hqdefault.jpg', 'SgmJ5Yk89-0', NOW(), NOW()),
    (308, '(Demo)응급실(쾌걸춘향 OST)', 'izi', 'https://youtu.be/xyjxIhpm8Qo?list=RDxyjxIhpm8Qo&t=92&end=122', 30, 'guides/308.npz', 'demo', 'https://img.youtube.com/vi/xyjxIhpm8Qo/hqdefault.jpg', 'xyjxIhpm8Qo', NOW(), NOW()),
    (309, '(Demo)비밀번호486', '윤하', 'https://youtu.be/RNqXM7T7f_A?list=PLcsfMW63TYGhObbghQJ6CH8shpri_hiRK&t=58&end=71', 13, 'guides/309.npz', 'demo', 'https://img.youtube.com/vi/RNqXM7T7f_A/hqdefault.jpg', 'RNqXM7T7f_A', NOW(), NOW()),
    (310, '(Demo)하늘을 달리다', '이적', 'https://youtu.be/2pN87QdvMaM?list=RD2pN87QdvMaM&t=117&end=132', 15, 'guides/310.npz', 'demo', 'https://img.youtube.com/vi/2pN87QdvMaM/hqdefault.jpg', '2pN87QdvMaM', NOW(), NOW()),
    (311, '(Demo)눈의 꽃(미안하다 사랑한다 OST)', '박효신', 'https://youtu.be/isUdfdszLXs?list=RDisUdfdszLXs&t=89&end=106', 17, 'guides/311.npz', 'demo', 'https://img.youtube.com/vi/isUdfdszLXs/hqdefault.jpg', 'isUdfdszLXs', NOW(), NOW())
ON CONFLICT (id) DO UPDATE SET
    title = EXCLUDED.title,
    artist = EXCLUDED.artist,
    youtube_url = EXCLUDED.youtube_url,
    duration_sec = EXCLUDED.duration_sec,
    guide_npz_path = EXCLUDED.guide_npz_path,
    genre = EXCLUDED.genre,
    cover_image_url = EXCLUDED.cover_image_url,
    youtube_video_id = EXCLUDED.youtube_video_id,
    updated_at = NOW();

DELETE FROM song_sections WHERE song_id BETWEEN 302 AND 311;

INSERT INTO song_sections (song_id, start_time_sec, end_time_sec, label) VALUES
    (302, 0, 10, 'Demo Highlight'),
    (303, 0, 20, 'Demo Highlight'),
    (304, 0, 19, 'Demo Highlight'),
    (305, 0, 27, 'Demo Highlight'),
    (306, 0, 18, 'Demo Highlight'),
    (307, 0, 26, 'Demo Highlight'),
    (308, 0, 30, 'Demo Highlight'),
    (309, 0, 13, 'Demo Highlight'),
    (310, 0, 15, 'Demo Highlight'),
    (311, 0, 17, 'Demo Highlight');

SELECT setval(pg_get_serial_sequence('songs', 'id'), GREATEST((SELECT MAX(id) FROM songs), 311), true);
SELECT setval(pg_get_serial_sequence('song_sections', 'id'), GREATEST((SELECT MAX(id) FROM song_sections), 1), true);

COMMIT;
