"""Заполнение базы демонстрационными данными"""
import sqlite3, os
from datetime import date, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), 'journal.db')
conn = sqlite3.connect(DB_PATH)

groups = ['ИТ-21', 'ЭК-22', 'МЕН-23']
for g in groups:
    try:
        conn.execute('INSERT INTO groups (name) VALUES (?)', (g,))
    except:
        pass
conn.commit()

gids = {row[0]: row[1] for row in conn.execute('SELECT id, name FROM groups')}

students_data = {
    'ИТ-21': [
        ('Иванов', 'Алексей', 'Петрович'),
        ('Петрова', 'Мария', 'Сергеевна'),
        ('Сидоров', 'Дмитрий', 'Александрович'),
        ('Козлова', 'Анна', 'Витальевна'),
        ('Новиков', 'Кирилл', 'Олегович'),
    ],
    'ЭК-22': [
        ('Морозов', 'Иван', 'Николаевич'),
        ('Волкова', 'Екатерина', 'Павловна'),
        ('Зайцев', 'Михаил', 'Андреевич'),
        ('Смирнова', 'Ольга', 'Ивановна'),
    ],
    'МЕН-23': [
        ('Орлов', 'Сергей', 'Владимирович'),
        ('Лебедева', 'Юлия', 'Константиновна'),
        ('Соколов', 'Павел', 'Дмитриевич'),
    ],
}

sids = {}
for gname, studs in students_data.items():
    gid = [k for k, v in gids.items() if v == gname][0]
    for ln, fn, mn in studs:
        cur = conn.execute(
            'INSERT OR IGNORE INTO students (last_name, first_name, middle_name, group_id) VALUES (?,?,?,?)',
            (ln, fn, mn, gid)
        )
        sid = cur.lastrowid
        if sid:
            sids[(gname, ln)] = sid
conn.commit()

today = date.today()
retakes_data = [
    (today - timedelta(days=14), 'Математика', 'ИТ-21'),
    (today - timedelta(days=7), 'Физика', 'ИТ-21'),
    (today - timedelta(days=5), 'Экономика', 'ЭК-22'),
    (today - timedelta(days=2), 'Менеджмент', 'МЕН-23'),
]

import random
for dt, subj, gname in retakes_data:
    gid = [k for k, v in gids.items() if v == gname][0]
    cur = conn.execute(
        'INSERT INTO retakes (date, subject, group_id) VALUES (?,?,?)',
        (dt.isoformat(), subj, gid)
    )
    rid = cur.lastrowid
    studs = conn.execute('SELECT id FROM students WHERE group_id=?', (gid,)).fetchall()
    for s in studs:
        present = random.random() > 0.3
        grade = random.choice(['5','4','3','','зачёт']) if present else ''
        conn.execute(
            'INSERT OR IGNORE INTO attendance (retake_id, student_id, present, grade) VALUES (?,?,?,?)',
            (rid, s[0], 1 if present else 0, grade)
        )
conn.commit()
conn.close()
print("✓ Демо-данные загружены!")
