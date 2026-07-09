import os
import uuid
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, jsonify, send_from_directory, g

app = Flask(__name__)
app.config['SECRET_KEY'] = '408-exam-secret-key'
app.config['UPLOAD_FOLDER'] = os.path.join(app.static_folder, 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5MB
app.config['ALLOWED_EXTENSIONS'] = {'jpg', 'jpeg', 'png', 'gif', 'webp'}

DATABASE = os.path.join(app.instance_path, 'exam408.db')

# ── 确保目录存在 ──────────────────────────────────────────────
os.makedirs(app.instance_path, exist_ok=True)
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


# ── 数据库工具 ──────────────────────────────────────────────
def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript('''
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            color TEXT NOT NULL DEFAULT '#6366f1'
        );

        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            question_type TEXT NOT NULL CHECK(question_type IN ('choice', 'essay')),
            is_real_exam INTEGER DEFAULT 0,
            exam_year INTEGER,
            exam_number INTEGER,
            stem TEXT NOT NULL,
            stem_image TEXT,
            explanation TEXT NOT NULL,
            explanation_image TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        );

        CREATE TABLE IF NOT EXISTS choices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER NOT NULL,
            label TEXT NOT NULL CHECK(label IN ('A','B','C','D')),
            content TEXT NOT NULL,
            FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS answer_key (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER NOT NULL UNIQUE,
            correct_answer TEXT NOT NULL CHECK(correct_answer IN ('A','B','C','D')),
            FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS practice_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            user_answer TEXT,
            is_correct INTEGER,
            practiced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (question_id) REFERENCES questions(id),
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        );
    ''')

    # 插入默认科目
    default_subjects = [
        ('数据结构', '#ef4444'),
        ('计算机组成原理', '#f59e0b'),
        ('操作系统', '#10b981'),
        ('计算机网络', '#3b82f6'),
    ]
    for name, color in default_subjects:
        db.execute(
            "INSERT OR IGNORE INTO subjects (name, color) VALUES (?, ?)",
            (name, color)
        )
    db.commit()
    db.close()


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def save_upload(file):
    """保存上传文件，返回相对路径"""
    if file and allowed_file(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        unique_name = f"{uuid.uuid4().hex}.{ext}"
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
        return f"uploads/{unique_name}"
    return None


# ── 页面路由 ──────────────────────────────────────────────
@app.route('/')
def index():
    """刷题首页"""
    db = get_db()
    subjects = db.execute("SELECT * FROM subjects ORDER BY id").fetchall()
    return render_template('index.html', subjects=subjects)


@app.route('/add')
def add_page():
    """录入页面"""
    db = get_db()
    subjects = db.execute("SELECT * FROM subjects ORDER BY id").fetchall()
    return render_template('add.html', subjects=subjects)


@app.route('/stats')
def stats_page():
    """统计页面"""
    db = get_db()
    subjects = db.execute("SELECT * FROM subjects ORDER BY id").fetchall()

    stats = []
    total_questions = db.execute("SELECT COUNT(*) as cnt FROM questions").fetchone()['cnt']
    total_practices = db.execute("SELECT COUNT(*) as cnt FROM practice_log").fetchone()['cnt']

    for subj in subjects:
        total = db.execute(
            "SELECT COUNT(*) as cnt FROM questions WHERE subject_id = ?", (subj['id'],)
        ).fetchone()['cnt']

        correct = db.execute('''
            SELECT COUNT(*) as cnt FROM practice_log
            WHERE subject_id = ? AND is_correct = 1
        ''', (subj['id'],)).fetchone()['cnt']

        wrong = db.execute('''
            SELECT COUNT(*) as cnt FROM practice_log
            WHERE subject_id = ? AND is_correct = 0
        ''', (subj['id'],)).fetchone()['cnt']

        total_subj_practice = correct + wrong
        accuracy = round(correct / total_subj_practice * 100, 1) if total_subj_practice > 0 else 0

        stats.append({
            'name': subj['name'],
            'color': subj['color'],
            'total': total,
            'correct': correct,
            'wrong': wrong,
            'accuracy': accuracy,
        })

    return render_template('stats.html', subjects=subjects, stats=stats,
                           total_questions=total_questions, total_practices=total_practices)


# ── API 路由 ──────────────────────────────────────────────
@app.route('/api/random_question')
def random_question():
    """随机获取一道题目"""
    db = get_db()
    subject_id = request.args.get('subject_id', '').strip()
    subject_id = int(subject_id) if subject_id else None
    exclude_raw = request.args.get('exclude', '').strip()

    excluded = []
    if exclude_raw:
        try:
            excluded = [int(x.strip()) for x in exclude_raw.split(',') if x.strip()]
        except ValueError:
            pass

    query = "SELECT * FROM questions WHERE 1=1"
    params = []

    if subject_id:
        query += " AND subject_id = ?"
        params.append(subject_id)

    if excluded:
        placeholders = ','.join('?' * len(excluded))
        query += f" AND id NOT IN ({placeholders})"
        params.extend(excluded)

    query += " ORDER BY RANDOM() LIMIT 1"

    question = db.execute(query, params).fetchone()

    if not question:
        return jsonify(None)

    # 获取科目名和颜色
    subject = db.execute("SELECT * FROM subjects WHERE id = ?", (question['subject_id'],)).fetchone()

    result = dict(question)
    result['subject_name'] = subject['name']
    result['subject_color'] = subject['color']

    # 统计可选题数
    count_query = "SELECT COUNT(*) as cnt FROM questions WHERE 1=1"
    count_params = []
    if subject_id:
        count_query += " AND subject_id = ?"
        count_params.append(subject_id)
    total_count = db.execute(count_query, count_params).fetchone()['cnt']
    result['total_count'] = total_count

    # 选择题：获取选项和答案
    if question['question_type'] == 'choice':
        choices = db.execute(
            "SELECT label, content FROM choices WHERE question_id = ? ORDER BY label",
            (question['id'],)
        ).fetchall()
        result['choices'] = [dict(c) for c in choices]

        answer = db.execute(
            "SELECT correct_answer FROM answer_key WHERE question_id = ?",
            (question['id'],)
        ).fetchone()
        result['correct_answer'] = answer['correct_answer'] if answer else None

    return jsonify(result)


@app.route('/api/record_practice', methods=['POST'])
def record_practice():
    """记录练习结果"""
    db = get_db()
    data = request.get_json()
    db.execute(
        "INSERT INTO practice_log (question_id, subject_id, user_answer, is_correct) VALUES (?, ?, ?, ?)",
        (data['question_id'], data['subject_id'], data.get('user_answer'), data.get('is_correct'))
    )
    db.commit()
    return jsonify({'ok': True})


@app.route('/api/submit_question', methods=['POST'])
def submit_question():
    """提交录入题目"""
    db = get_db()

    subject_id = int(request.form['subject_id'])
    question_type = request.form['question_type']
    is_real_exam = 1 if request.form.get('is_real_exam') == 'on' else 0
    exam_year = request.form.get('exam_year', type=int) if is_real_exam else None
    exam_number = request.form.get('exam_number', type=int) if is_real_exam else None
    stem = request.form['stem']
    explanation = request.form['explanation']

    stem_image = save_upload(request.files.get('stem_image'))
    explanation_image = save_upload(request.files.get('explanation_image'))

    cursor = db.execute(
        '''INSERT INTO questions (subject_id, question_type, is_real_exam, exam_year, exam_number,
           stem, stem_image, explanation, explanation_image)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
        (subject_id, question_type, is_real_exam, exam_year, exam_number,
         stem, stem_image, explanation, explanation_image)
    )
    question_id = cursor.lastrowid

    if question_type == 'choice':
        for label in ['A', 'B', 'C', 'D']:
            db.execute(
                "INSERT INTO choices (question_id, label, content) VALUES (?, ?, ?)",
                (question_id, label, request.form[f'option_{label}'])
            )
        db.execute(
            "INSERT INTO answer_key (question_id, correct_answer) VALUES (?, ?)",
            (question_id, request.form['correct_answer'])
        )

    db.commit()
    return redirect(url_for('index') + '?msg=录入成功')


# ── 静态文件 ──────────────────────────────────────────────
@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# ── 启动 ──────────────────────────────────────────────
if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5007)
