"""Persistance locale SQLite : profil allergique + historique de recherches + cache relationnel des menus.

Aucune position GPS n'est enregistrée sans recherche explicite ; l'existant (`profile`) reste 100 % compatible.
"""
from contextlib import closing
from datetime import datetime, timezone
import json
import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.getenv("ALLERGYFINDER_DB_PATH") or (Path(__file__).resolve().parents[1] / "data" / "profile.sqlite3"))


def _connect(path=DB_PATH):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS profile (
            id INTEGER PRIMARY KEY CHECK (id=1),
            allergens TEXT NOT NULL,
            custom_allergens TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS searches (
            id TEXT PRIMARY KEY,
            label TEXT NOT NULL DEFAULT '',
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            radius_m INTEGER NOT NULL,
            mode TEXT NOT NULL,
            result_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS restaurants (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            cuisine TEXT NOT NULL DEFAULT 'Non renseignée',
            address TEXT NOT NULL DEFAULT 'Non renseignée',
            website TEXT,
            menu_url TEXT,
            source TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS menus (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            restaurant_id TEXT NOT NULL,
            source_url TEXT,
            source_kind TEXT NOT NULL,
            state TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            retrieved_at TEXT NOT NULL,
            FOREIGN KEY (restaurant_id) REFERENCES restaurants(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS menu_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            menu_id INTEGER NOT NULL,
            plat TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            record_type TEXT NOT NULL DEFAULT 'dish',
            page INTEGER,
            status TEXT,
            informative INTEGER NOT NULL DEFAULT 0,
            findings_json TEXT NOT NULL DEFAULT '[]',
            estimated_json TEXT NOT NULL DEFAULT '[]',
            FOREIGN KEY (menu_id) REFERENCES menus(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_menus_restaurant ON menus(restaurant_id);
        CREATE INDEX IF NOT EXISTS idx_menu_items_menu ON menu_items(menu_id);
        """
    )
    conn.commit()
    return conn


def _now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Profil utilisateur (API historique 100 % préservée)
# ---------------------------------------------------------------------------

def save_profile(allergens, custom_allergens, path=DB_PATH):
    with closing(_connect(path)) as conn:
        conn.execute(
            """INSERT INTO profile(id, allergens, custom_allergens) VALUES (1, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                allergens=excluded.allergens,
                custom_allergens=excluded.custom_allergens""",
            (json.dumps(list(allergens), ensure_ascii=False), str(custom_allergens or "")),
        )
        conn.commit()


def load_profile(path=DB_PATH):
    with closing(_connect(path)) as conn:
        row = conn.execute(
            "SELECT allergens, custom_allergens FROM profile WHERE id=1"
        ).fetchone()
    if row is None:
        return {"allergens": [], "custom_allergens": ""}
    return {"allergens": json.loads(row["allergens"]), "custom_allergens": row["custom_allergens"]}


def delete_profile(path=DB_PATH):
    with closing(_connect(path)) as conn:
        conn.execute("DELETE FROM profile WHERE id=1")
        conn.commit()


# ---------------------------------------------------------------------------
# Historique de recherches et restaurants / menus analysés
# ---------------------------------------------------------------------------

def save_search(search_id, latitude, longitude, radius_m, mode, result_count, label="", path=DB_PATH):
    with closing(_connect(path)) as conn:
        conn.execute(
            """INSERT INTO searches(id, label, latitude, longitude, radius_m, mode, result_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                label=excluded.label,
                result_count=excluded.result_count""",
            (str(search_id), str(label or ""), float(latitude), float(longitude), int(radius_m), str(mode), int(result_count), _now_iso()),
        )
        conn.commit()


def list_searches(limit=10, path=DB_PATH):
    with closing(_connect(path)) as conn:
        rows = conn.execute(
            "SELECT id, label, latitude, longitude, radius_m, mode, result_count, created_at "
            "FROM searches ORDER BY created_at DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
    return [dict(r) for r in rows]


def upsert_restaurant(restaurant, path=DB_PATH):
    with closing(_connect(path)) as conn:
        conn.execute(
            """INSERT INTO restaurants(id, name, latitude, longitude, cuisine, address, website, menu_url, source, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name,
                latitude=excluded.latitude,
                longitude=excluded.longitude,
                cuisine=excluded.cuisine,
                address=excluded.address,
                website=excluded.website,
                menu_url=excluded.menu_url,
                source=excluded.source,
                updated_at=excluded.updated_at""",
            (
                str(restaurant["id"]),
                str(restaurant["name"]),
                float(restaurant["latitude"]),
                float(restaurant["longitude"]),
                str(restaurant.get("cuisine") or "Non renseignée"),
                str(restaurant.get("address") or "Non renseignée"),
                restaurant.get("website"),
                restaurant.get("menu_url"),
                str(restaurant.get("source") or "openstreetmap"),
                _now_iso(),
            ),
        )
        conn.commit()


def save_analyzed_menu(restaurant, menu_source, analyzed_rows=None, path=DB_PATH):
    """Enregistre un restaurant, la source de son menu et ses plats analysés sans doublons."""
    if not restaurant or not menu_source:
        return None
    upsert_restaurant(restaurant, path=path)
    urls = menu_source.get("urls") or []
    primary_url = urls[0] if urls else None
    with closing(_connect(path)) as conn:
        # Remplace proprement le snapshot précédent pour éviter la duplication
        conn.execute("DELETE FROM menus WHERE restaurant_id = ?", (str(restaurant["id"]),))
        cursor = conn.execute(
            """INSERT INTO menus(restaurant_id, source_url, source_kind, state, note, retrieved_at)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (
                str(restaurant["id"]),
                primary_url,
                str(menu_source.get("kind") or "web"),
                str(menu_source.get("state") or "unavailable"),
                str(menu_source.get("note") or ""),
                str(menu_source.get("retrieved_at") or _now_iso()),
            ),
        )
        menu_id = cursor.lastrowid
        rows = analyzed_rows if analyzed_rows is not None else (menu_source.get("records") or [])
        for row in rows:
            conn.execute(
                """INSERT INTO menu_items(
                    menu_id, plat, description, record_type, page, status, informative, findings_json, estimated_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    menu_id,
                    str(row.get("plat") or ""),
                    str(row.get("description") or ""),
                    str(row.get("record_type") or "dish"),
                    row.get("page"),
                    row.get("status"),
                    int(bool(row.get("informative", False))),
                    json.dumps(row.get("findings") or [], ensure_ascii=False),
                    json.dumps(row.get("estimated_findings") or [], ensure_ascii=False),
                ),
            )
        conn.commit()
    return menu_id


def get_menu_for_restaurant(restaurant_id, path=DB_PATH):
    with closing(_connect(path)) as conn:
        menu = conn.execute(
            "SELECT * FROM menus WHERE restaurant_id = ? ORDER BY id DESC LIMIT 1",
            (str(restaurant_id),),
        ).fetchone()
        if menu is None:
            return None
        items = conn.execute(
            "SELECT * FROM menu_items WHERE menu_id = ? ORDER BY id ASC",
            (menu["id"],),
        ).fetchall()
    return {
        **dict(menu),
        "items": [
            {
                **dict(it),
                "findings": json.loads(it["findings_json"]),
                "estimated_findings": json.loads(it["estimated_json"]),
                "informative": bool(it["informative"]),
            }
            for it in items
        ],
    }


def database_stats(path=DB_PATH):
    """Retourne les compteurs réels stockés en base SQLite."""
    with closing(_connect(path)) as conn:
        return {
            "has_profile": conn.execute("SELECT COUNT(*) FROM profile").fetchone()[0] > 0,
            "searches": conn.execute("SELECT COUNT(*) FROM searches").fetchone()[0],
            "restaurants": conn.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0],
            "menus": conn.execute("SELECT COUNT(*) FROM menus").fetchone()[0],
            "menu_items": conn.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0],
        }
