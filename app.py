from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import sqlite3
from datetime import datetime
import json
from werkzeug.utils import secure_filename
from ocr_parser import parse_bill_image
import uuid

app = Flask(__name__, static_folder='static')
CORS(app)

# 配置
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

# 确保上传目录存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs('static', exist_ok=True)

# 初始化数据库
def init_db():
    conn = sqlite3.connect('bills.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_id TEXT UNIQUE NOT NULL,
            merchant_name TEXT,
            amount REAL,
            date TEXT,
            bill_type TEXT,
            image_path TEXT,
            raw_text TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'files' not in request.files:
        return jsonify({'error': '没有文件上传'}), 400
    
    files = request.files.getlist('files')
    if not files or files[0].filename == '':
        return jsonify({'error': '没有选择文件'}), 400
    
    results = []
    
    for file in files:
        if file and allowed_file(file.filename):
            # 生成唯一文件名
            file_ext = file.filename.rsplit('.', 1)[1].lower()
            unique_filename = f"{uuid.uuid4()}.{file_ext}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            file.save(filepath)
            
            try:
                # OCR识别和解析
                bill_data = parse_bill_image(filepath)
                
                # 保存到数据库
                bill_id = str(uuid.uuid4())
                conn = sqlite3.connect('bills.db')
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO bills (bill_id, merchant_name, amount, date, bill_type, image_path, raw_text)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    bill_id,
                    bill_data.get('merchant_name', ''),
                    bill_data.get('amount', 0),
                    bill_data.get('date', ''),
                    bill_data.get('bill_type', 'unknown'),
                    unique_filename,
                    bill_data.get('raw_text', '')
                ))
                conn.commit()
                conn.close()
                
                results.append({
                    'success': True,
                    'bill_id': bill_id,
                    'merchant_name': bill_data.get('merchant_name', ''),
                    'amount': bill_data.get('amount', 0),
                    'date': bill_data.get('date', ''),
                    'bill_type': bill_data.get('bill_type', 'unknown'),
                    'image_path': f'/api/image/{unique_filename}'
                })
            except Exception as e:
                results.append({
                    'success': False,
                    'filename': file.filename,
                    'error': str(e)
                })
        else:
            results.append({
                'success': False,
                'filename': file.filename,
                'error': '不支持的文件格式'
            })
    
    return jsonify({'results': results})

@app.route('/api/bills', methods=['GET'])
def get_bills():
    conn = sqlite3.connect('bills.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 支持分页和筛选
    page = int(request.args.get('page', 1))
    limit = int(request.args.get('limit', 20))
    offset = (page - 1) * limit
    
    query = 'SELECT * FROM bills ORDER BY created_at DESC LIMIT ? OFFSET ?'
    cursor.execute(query, (limit, offset))
    
    bills = []
    for row in cursor.fetchall():
        bills.append({
            'id': row['bill_id'],
            'merchant_name': row['merchant_name'],
            'amount': row['amount'],
            'date': row['date'],
            'bill_type': row['bill_type'],
            'image_path': f'/api/image/{row["image_path"]}',
            'created_at': row['created_at']
        })
    
    # 获取总数
    cursor.execute('SELECT COUNT(*) as total FROM bills')
    total = cursor.fetchone()['total']
    
    conn.close()
    
    return jsonify({
        'bills': bills,
        'total': total,
        'page': page,
        'limit': limit
    })

@app.route('/api/bills/<bill_id>', methods=['DELETE'])
def delete_bill(bill_id):
    conn = sqlite3.connect('bills.db')
    cursor = conn.cursor()
    
    # 获取图片路径
    cursor.execute('SELECT image_path FROM bills WHERE bill_id = ?', (bill_id,))
    row = cursor.fetchone()
    
    if row:
        # 删除文件
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], row[0])
        if os.path.exists(image_path):
            os.remove(image_path)
        
        # 删除数据库记录
        cursor.execute('DELETE FROM bills WHERE bill_id = ?', (bill_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    else:
        conn.close()
        return jsonify({'error': '账单不存在'}), 404

@app.route('/api/image/<filename>')
def get_image(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/api/stats', methods=['GET'])
def get_stats():
    conn = sqlite3.connect('bills.db')
    cursor = conn.cursor()
    
    # 总金额
    cursor.execute('SELECT SUM(amount) as total FROM bills')
    total_amount = cursor.fetchone()[0] or 0
    
    # 总数量
    cursor.execute('SELECT COUNT(*) as count FROM bills')
    total_count = cursor.fetchone()[0]
    
    # 按类型统计
    cursor.execute('SELECT bill_type, COUNT(*) as count, SUM(amount) as total FROM bills GROUP BY bill_type')
    type_stats = {}
    for row in cursor.fetchall():
        type_stats[row[0]] = {
            'count': row[1],
            'total': row[2] or 0
        }
    
    conn.close()
    
    return jsonify({
        'total_amount': total_amount,
        'total_count': total_count,
        'type_stats': type_stats
    })

if __name__ == '__main__':
    init_db()
    print("数据库初始化完成")
    print("启动服务器: http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)
