import sqlite3
import subprocess
import shlex
import webbrowser
import os
import tempfile

DB_PATH = "music.db"

def build_search_items():
    """Return a unified list of artists, albums, and songs."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    items = []

    # Artists
    c.execute("SELECT id, name FROM artists ORDER BY name")
    for a_id, name in c.fetchall():
        items.append(f"Artist | {name} | {a_id}")

    # Albums
    c.execute("SELECT id, name FROM albums ORDER BY name")
    for alb_id, name in c.fetchall():
        items.append(f"Album  | {name} | {alb_id}")

    # Songs
    c.execute("SELECT id, title, media_ref FROM songs ORDER BY title")
    for s_id, title, media_ref in c.fetchall():
        items.append(f"Song   | {title} | {s_id} | {media_ref or ''}")

    conn.close()
    return items


def preview_script_path():
    """
    Write a temporary Python script for fzf preview.
    The highlighted line is passed as first argument (sys.argv[1]).
    """
    script = (
        r"""
import sqlite3
import sys

DB_PATH = '"""
        + DB_PATH
        + """'

line = sys.argv[1].strip()
parts = [p.strip() for p in line.split('|')]
typ = parts[0]

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

if typ == 'Artist':
    artist_id = parts[2]
    c.execute('''
        SELECT DISTINCT albums.name
        FROM albums
        JOIN album_artists aa ON aa.album_id = albums.id
        WHERE aa.artist_id=?
        ORDER BY albums.name
    ''', (artist_id,))
    albums = [a[0] for a in c.fetchall()]
    print('Albums: ' + (', '.join(albums) if albums else '(none)'))

elif typ == 'Album':
    album_id = parts[2]
    c.execute('''
        SELECT artists.name
        FROM album_artists aa
        JOIN artists ON aa.artist_id = artists.id
        WHERE aa.album_id=?
        ORDER BY artists.id
    ''', (album_id,))
    artists = [r[0] for r in c.fetchall()]
    c.execute('SELECT title FROM songs WHERE album_id=? ORDER BY title', (album_id,))
    songs = [s[0] for s in c.fetchall()]
    print('Artists: ' + (', '.join(artists) if artists else '(none)'))
    print('Songs: ' + (', '.join(songs) if songs else '(none)'))

elif typ == 'Song':
    song_id = parts[2]
    media_ref = parts[3] if len(parts) > 3 else ''
    c.execute('''
        SELECT artists.name
        FROM song_artists sa
        JOIN artists ON sa.artist_id = artists.id
        WHERE sa.song_id=?
        ORDER BY artists.id
    ''', (song_id,))
    artists = [r[0] for r in c.fetchall()]
    print('Artists: ' + (', '.join(artists) if artists else '(none)'))
    print('Media: ' + (media_ref if media_ref else '(none)'))

conn.close()
"""
    )
    return script


def play_song(media_ref):
    """Open local file or YouTube link in default browser."""
    if not media_ref:
        print("No media reference.")
        input("Press Enter to continue...")
        return

    # If it looks like a YouTube ID, prepend URL
    if (
        media_ref.startswith("http") or len(media_ref) <= 20
    ):  # rough check for URL or YouTube ID
        # stream with mpv
        media_ref = f"https://www.youtube.com/watch?v={media_ref}"
        print(f"Opening: {media_ref}")
        webbrowser.open(media_ref)
    else:
        # local file path
        if os.path.exists(media_ref):
            subprocess.run(["mpv", media_ref])
        else:
            print("File not found:", media_ref)
            input("Press Enter to continue...")


def edit_item(conn, typ, item_id):
    """Edit song, album, or artist."""
    c = conn.cursor()
    if typ == "Song":
        new_title = input("New song title (leave empty to keep): ").strip()
        if new_title:
            c.execute("UPDATE songs SET title=? WHERE id=?", (new_title, item_id))
        new_media = input("New media reference (file path or YouTube ID): ").strip()
        if new_media:
            c.execute("UPDATE songs SET media_ref=? WHERE id=?", (new_media, item_id))
    elif typ == "Album":
        new_name = input("New album name: ").strip()
        if new_name:
            c.execute("UPDATE albums SET name=? WHERE id=?", (new_name, item_id))
    elif typ == "Artist":
        new_name = input("New artist name: ").strip()
        if new_name:
            c.execute("UPDATE artists SET name=? WHERE id=?", (new_name, item_id))
    conn.commit()
    print(f"{typ} updated successfully.")
    input("Press Enter to continue...")


def run_fzf_interactive():
    import tempfile

    items = build_search_items()
    preview_code = preview_script_path()

    # Use shlex.quote to safely pass multi-line script
    preview_cmd = f"python3 -c {shlex.quote(preview_code)} {{}}"

    while True:
        fzf_cmd = [
            "fzf",
            "--height=80%",
            "--reverse",
            "--border",
            "--ansi",
            "--prompt=Search> ",
            "--preview",
            preview_cmd,
            "--preview-window=right:50%",
            "--expect=enter,ctrl-e",
        ]
        proc = subprocess.Popen(
            fzf_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
        )
        # join items with newlines
        out, _ = proc.communicate("\n".join(items))
        if not out:
            break

        lines = out.strip().splitlines()
        key_pressed = lines[0]  # enter, p, e, q
        selection = lines[1] if len(lines) > 1 else None

        if not selection:
            break

        parts = [p.strip() for p in selection.split("|")]
        typ = parts[0]
        item_id = parts[2]
        media_ref = parts[3] if typ == "Song" and len(parts) > 3 else None

        conn = sqlite3.connect(DB_PATH)

        if key_pressed == "ctrl-e":
            edit_item(conn, typ, item_id)
            items = build_search_items()  # reload after edit
        elif key_pressed == "enter":
            if typ == "Song":
                play_song(media_ref)
            else:
                print(f"Selected {typ}: {parts[1]}")
                input("Press Enter to continue...")

        conn.close()


if __name__ == "__main__":
    run_fzf_interactive()
