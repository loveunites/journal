from flask import Flask, render_template, request, redirect, url_for, jsonify, flash
import sqlite3
import os
from datetime import datetime, date

app = Flask(__name__)
app.secret_key = 'journal-secret-key-2024'

DB_PATH = os.path.join(os.path.dirname(__file__), 'journal.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            last_name TEXT NOT NULL,
            first_name TEXT NOT NULL,
            middle_name TEXT,
            group_id INTEGER NOT NULL,
            FOREIGN KEY (group_id) REFERENCES groups(id)
        );
        CREATE TABLE IF NOT EXISTS retakes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            subject TEXT NOT NULL,
            group_id INTEGER NOT NULL,
            notes TEXT,
            FOREIGN KEY (group_id) REFERENCES groups(id)
        );
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            retake_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            present INTEGER DEFAULT 0,
            grade TEXT,
            UNIQUE(retake_id, student_id),
            FOREIGN KEY (retake_id) REFERENCES retakes(id),
            FOREIGN KEY (student_id) REFERENCES students(id)
        );
    ''')
    conn.commit()
    conn.close()

init_db()

# ─── ГЛАВНАЯ ────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    conn = get_db()
    groups_count = conn.execute('SELECT COUNT(*) FROM groups').fetchone()[0]
    students_count = conn.execute('SELECT COUNT(*) FROM students').fetchone()[0]
    retakes_count = conn.execute('SELECT COUNT(*) FROM retakes').fetchone()[0]
    recent_retakes = conn.execute('''
        SELECT r.id, r.date, r.subject, g.name as group_name,
               COUNT(a.id) as total,
               SUM(a.present) as present_count
        FROM retakes r
        JOIN groups g ON r.group_id = g.id
        LEFT JOIN attendance a ON a.retake_id = r.id
        GROUP BY r.id
        ORDER BY r.date DESC LIMIT 5
    ''').fetchall()
    conn.close()
    return render_template('index.html',
        groups_count=groups_count,
        students_count=students_count,
        retakes_count=retakes_count,
        recent_retakes=recent_retakes
    )

# ─── ГРУППЫ ─────────────────────────────────────────────────────────────────

@app.route('/groups')
def groups():
    conn = get_db()
    groups = conn.execute('''
        SELECT g.*, COUNT(s.id) as student_count
        FROM groups g
        LEFT JOIN students s ON s.group_id = g.id
        GROUP BY g.id ORDER BY g.name
    ''').fetchall()
    conn.close()
    return render_template('groups.html', groups=groups)

@app.route('/groups/add', methods=['POST'])
def add_group():
    name = request.form.get('name', '').strip()
    if not name:
        flash('Название группы не может быть пустым', 'error')
        return redirect(url_for('groups'))
    conn = get_db()
    try:
        conn.execute('INSERT INTO groups (name) VALUES (?)', (name,))
        conn.commit()
        flash(f'Группа «{name}» добавлена', 'success')
    except sqlite3.IntegrityError:
        flash(f'Группа «{name}» уже существует', 'error')
    conn.close()
    return redirect(url_for('groups'))

@app.route('/groups/delete/<int:gid>', methods=['POST'])
def delete_group(gid):
    conn = get_db()
    conn.execute('DELETE FROM groups WHERE id=?', (gid,))
    conn.commit()
    conn.close()
    flash('Группа удалена', 'success')
    return redirect(url_for('groups'))

# ─── СТУДЕНТЫ ────────────────────────────────────────────────────────────────

@app.route('/students')
def students():
    group_id = request.args.get('group_id', '')
    conn = get_db()
    groups = conn.execute('SELECT * FROM groups ORDER BY name').fetchall()
    query = '''
        SELECT s.*, g.name as group_name
        FROM students s JOIN groups g ON s.group_id = g.id
    '''
    params = []
    if group_id:
        query += ' WHERE s.group_id = ?'
        params.append(group_id)
    query += ' ORDER BY g.name, s.last_name, s.first_name'
    students = conn.execute(query, params).fetchall()
    conn.close()
    return render_template('students.html', students=students, groups=groups, selected_group=group_id)

@app.route('/students/add', methods=['POST'])
def add_student():
    last_name = request.form.get('last_name', '').strip()
    first_name = request.form.get('first_name', '').strip()
    middle_name = request.form.get('middle_name', '').strip()
    group_id = request.form.get('group_id', '')
    if not all([last_name, first_name, group_id]):
        flash('Заполните обязательные поля', 'error')
        return redirect(url_for('students'))
    conn = get_db()
    conn.execute(
        'INSERT INTO students (last_name, first_name, middle_name, group_id) VALUES (?,?,?,?)',
        (last_name, first_name, middle_name or None, group_id)
    )
    conn.commit()
    conn.close()
    flash(f'Студент {last_name} {first_name} добавлен', 'success')
    return redirect(url_for('students'))

@app.route('/students/delete/<int:sid>', methods=['POST'])
def delete_student(sid):
    conn = get_db()
    conn.execute('DELETE FROM students WHERE id=?', (sid,))
    conn.commit()
    conn.close()
    flash('Студент удалён', 'success')
    return redirect(url_for('students'))

# ─── ПЕРЕСДАЧИ ───────────────────────────────────────────────────────────────

@app.route('/retakes')
def retakes():
    conn = get_db()
    groups = conn.execute('SELECT * FROM groups ORDER BY name').fetchall()
    retakes = conn.execute('''
        SELECT r.*, g.name as group_name,
               COUNT(a.id) as total,
               SUM(a.present) as present_count
        FROM retakes r
        JOIN groups g ON r.group_id = g.id
        LEFT JOIN attendance a ON a.retake_id = r.id
        GROUP BY r.id ORDER BY r.date DESC
    ''').fetchall()
    conn.close()
    return render_template('retakes.html', retakes=retakes, groups=groups,
                           today=date.today().isoformat())

@app.route('/retakes/add', methods=['POST'])
def add_retake():
    date_str = request.form.get('date', '')
    subject = request.form.get('subject', '').strip()
    group_id = request.form.get('group_id', '')
    notes = request.form.get('notes', '').strip()
    if not all([date_str, subject, group_id]):
        flash('Заполните все обязательные поля', 'error')
        return redirect(url_for('retakes'))
    conn = get_db()
    cur = conn.execute(
        'INSERT INTO retakes (date, subject, group_id, notes) VALUES (?,?,?,?)',
        (date_str, subject, group_id, notes or None)
    )
    retake_id = cur.lastrowid
    students = conn.execute('SELECT id FROM students WHERE group_id=?', (group_id,)).fetchall()
    for s in students:
        conn.execute(
            'INSERT OR IGNORE INTO attendance (retake_id, student_id, present) VALUES (?,?,0)',
            (retake_id, s['id'])
        )
    conn.commit()
    conn.close()
    flash('Пересдача добавлена', 'success')
    return redirect(url_for('attendance_view', retake_id=retake_id))

@app.route('/retakes/delete/<int:rid>', methods=['POST'])
def delete_retake(rid):
    conn = get_db()
    conn.execute('DELETE FROM attendance WHERE retake_id=?', (rid,))
    conn.execute('DELETE FROM retakes WHERE id=?', (rid,))
    conn.commit()
    conn.close()
    flash('Пересдача удалена', 'success')
    return redirect(url_for('retakes'))

# ─── ПОСЕЩАЕМОСТЬ ────────────────────────────────────────────────────────────

@app.route('/attendance/<int:retake_id>')
def attendance_view(retake_id):
    conn = get_db()
    retake = conn.execute('''
        SELECT r.*, g.name as group_name
        FROM retakes r JOIN groups g ON r.group_id = g.id
        WHERE r.id = ?
    ''', (retake_id,)).fetchone()
    if not retake:
        flash('Пересдача не найдена', 'error')
        return redirect(url_for('retakes'))
    attendance = conn.execute('''
        SELECT a.*, s.last_name, s.first_name, s.middle_name
        FROM attendance a JOIN students s ON a.student_id = s.id
        WHERE a.retake_id = ?
        ORDER BY s.last_name, s.first_name
    ''', (retake_id,)).fetchall()
    conn.close()
    return render_template('attendance.html', retake=retake, attendance=attendance)

@app.route('/attendance/save/<int:retake_id>', methods=['POST'])
def save_attendance(retake_id):
    data = request.get_json()
    conn = get_db()
    for item in data.get('records', []):
        conn.execute(
            'UPDATE attendance SET present=?, grade=? WHERE retake_id=? AND student_id=?',
            (1 if item.get('present') else 0, item.get('grade', ''), retake_id, item['student_id'])
        )
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})

# ─── ОТЧЁТЫ ──────────────────────────────────────────────────────────────────

@app.route('/reports')
def reports():
    conn = get_db()
    groups = conn.execute('SELECT * FROM groups ORDER BY name').fetchall()
    group_id = request.args.get('group_id', '')
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')

    query = '''
        SELECT s.last_name, s.first_name, s.middle_name, g.name as group_name,
               COUNT(a.id) as total_retakes,
               SUM(a.present) as attended,
               GROUP_CONCAT(
                   r.date || '|' || r.subject || '|' || a.present || '|' || COALESCE(a.grade,''),
                   ';'
               ) as details
        FROM students s
        JOIN groups g ON s.group_id = g.id
        LEFT JOIN attendance a ON a.student_id = s.id
        LEFT JOIN retakes r ON a.retake_id = r.id
        WHERE 1=1
    '''
    params = []
    if group_id:
        query += ' AND s.group_id = ?'
        params.append(group_id)
    if date_from:
        query += ' AND (r.date >= ? OR r.date IS NULL)'
        params.append(date_from)
    if date_to:
        query += ' AND (r.date <= ? OR r.date IS NULL)'
        params.append(date_to)
    query += ' GROUP BY s.id ORDER BY g.name, s.last_name'

    report_data = conn.execute(query, params).fetchall()
    conn.close()
    return render_template('reports.html',
        groups=groups, report_data=report_data,
        selected_group=group_id, date_from=date_from, date_to=date_to
    )

if __name__ == '__main__':
    app.run(debug=True, port=5050)
