import sqlite3
import csv
import os

DB_PATH = "music.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute(
        """CREATE TABLE IF NOT EXISTS artists (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE
    )"""
    )

    c.execute(
        """CREATE TABLE IF NOT EXISTS albums (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT
    )"""
    )

    c.execute(
        """CREATE TABLE IF NOT EXISTS album_artists (
        album_id INTEGER,
        artist_id INTEGER,
        PRIMARY KEY (album_id, artist_id),
        FOREIGN KEY (album_id) REFERENCES albums(id),
        FOREIGN KEY (artist_id) REFERENCES artists(id)
    )"""
    )

    c.execute(
        """CREATE TABLE IF NOT EXISTS songs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        album_id INTEGER,
        media_ref TEXT,
        FOREIGN KEY (album_id) REFERENCES albums(id)
    )"""
    )

    c.execute(
        """CREATE TABLE IF NOT EXISTS song_artists (
        song_id INTEGER,
        artist_id INTEGER,
        PRIMARY KEY (song_id, artist_id),
        FOREIGN KEY (song_id) REFERENCES songs(id),
        FOREIGN KEY (artist_id) REFERENCES artists(id)
    )"""
    )

    conn.commit()
    conn.close()
    print("✅ Database initialized:", DB_PATH)


def get_or_create_artist(conn, name):
    if not name:
        return None
    name = name.strip()
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO artists (name) VALUES (?)", (name,))
    c.execute("SELECT id FROM artists WHERE name=?", (name,))
    return c.fetchone()[0]


def get_or_create_album(conn, name):
    c = conn.cursor()
    name = name.strip() if name else "(Unknown Album)"
    c.execute("INSERT OR IGNORE INTO albums (name) VALUES (?)", (name,))
    c.execute("SELECT id FROM albums WHERE name=?", (name,))
    return c.fetchone()[0]


def import_csv(csv_path):
    if not os.path.exists(csv_path):
        print("❌ CSV file not found:", csv_path)
        return

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        # Identify all artist columns dynamically
        artist_columns = [col for col in reader.fieldnames if col.startswith("Artist Name")]

        for row in reader:
            media_ref = row.get("Media Ref") or None
            title = (row.get("Song Title") or "").strip()
            album_name = (row.get("Album Title") or "(Unknown Album)").strip()

            # Collect artist names (album & song artists same in this CSV)
            artist_names = [row[col].strip() for col in artist_columns if row.get(col) and row[col].strip()]
            if not title or not artist_names:
                continue

            # Album setup
            album_id = get_or_create_album(conn, album_name)
            for artist in artist_names:
                artist_id = get_or_create_artist(conn, artist)
                c.execute(
                    "INSERT OR IGNORE INTO album_artists (album_id, artist_id) VALUES (?, ?)",
                    (album_id, artist_id),
                )

            # Song setup
            c.execute(
                "INSERT OR IGNORE INTO songs (title, album_id, media_ref) VALUES (?, ?, ?)",
                (title, album_id, media_ref),
            )
            c.execute(
                "SELECT id FROM songs WHERE title=? AND album_id=?", (title, album_id)
            )
            song_id = c.fetchone()[0]

            for artist in artist_names:
                artist_id = get_or_create_artist(conn, artist)
                c.execute(
                    "INSERT OR IGNORE INTO song_artists (song_id, artist_id) VALUES (?, ?)",
                    (song_id, artist_id),
                )

    conn.commit()
    conn.close()
    print(f"✅ Imported {csv_path} successfully.")


def export_csv(csv_path):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Get all songs with album info
    songs = c.execute("""
        SELECT songs.id, songs.media_ref, songs.title, albums.name
        FROM songs
        JOIN albums ON songs.album_id = albums.id
        ORDER BY albums.name, songs.title
    """).fetchall()

    # Determine max number of artists in the DB
    max_artists = c.execute("""
        SELECT MAX(artist_count) FROM (
            SELECT COUNT(*) AS artist_count
            FROM song_artists
            GROUP BY song_id
        )
    """).fetchone()[0] or 0

    # Create dynamic headers
    headers = ["Media Ref", "Song Title", "Album Title"] + [f"Artist Name {i+1}" for i in range(max_artists)]

    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(headers)

        for song in songs:
            song_id, media_ref, title, album_name = song
            artists = c.execute("""
                SELECT artists.name
                FROM song_artists sa
                JOIN artists ON sa.artist_id = artists.id
                WHERE sa.song_id=?
                ORDER BY sa.artist_id
            """, (song_id,)).fetchall()
            artist_list = [a[0] for a in artists]

            # Pad to max_artists
            while len(artist_list) < max_artists:
                artist_list.append("")

            row = [media_ref, title, album_name] + artist_list
            writer.writerow(row)

    conn.close()
    print(f"✅ Exported to {csv_path}")


# --- CLI ---
if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python music_db.py init")
        print("  python music_db.py import <file.csv>")
        print("  python music_db.py export <file.csv>")
        sys.exit(0)

    cmd = sys.argv[1]
    if cmd == "init":
        init_db()
    elif cmd == "import" and len(sys.argv) == 3:
        import_csv(sys.argv[2])
    elif cmd == "export" and len(sys.argv) == 3:
        export_csv(sys.argv[2])
    else:
        print("❌ Invalid command or arguments.")
