import os
import configparser
import pyodbc
import io
from flask import Flask, render_template_string, request, redirect, send_file
import pandas as pd
from datetime import datetime, timedelta

app = Flask(__name__)

# --- CẤU HÌNH KẾT NỐI DB ---
def get_db_connection():
    config = configparser.ConfigParser()
    config_file = 'config.ini'
    abs_path = os.path.abspath(config_file)
    
    if not os.path.exists(abs_path):
        print(f"[!] KHONG TIM THAY FILE: {config_file}")
        raise FileNotFoundError(f"Missing {abs_path}")

    config.read(config_file, encoding='utf-8')
    db_config = config['DATABASE']
    
    conn_str = (
        f"DRIVER={db_config['driver']};"
        f"SERVER={db_config['server']};"
        f"DATABASE={db_config['database']};"
        f"UID={db_config['username']};"
        f"PWD={db_config['password']};"
        "Timeout=30;"
    )
    return pyodbc.connect(conn_str)

# --- GIAO DIỆN HTML (Giữ nguyên các tính năng lọc/cảnh báo) ---
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Quản lý Kết nối Server</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, sans-serif; margin: 20px; background-color: #f0f2f5; }
        .container { background: white; padding: 25px; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); max-width: 1400px; margin: auto; }
        h2 { color: #1a73e8; border-bottom: 2px solid #e8f0fe; padding-bottom: 10px; margin-top: 0; }
        .form-group { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 25px; background: #f8f9fa; padding: 15px; border-radius: 8px; }
        input, select, button { padding: 10px; border: 1px solid #ddd; border-radius: 6px; outline: none; }
        .btn-add { background: #28a745; color: white; border: none; cursor: pointer; grid-column: span 4; font-weight: bold; }
        .btn-export { background: #fd7e14; color: white; border: none; cursor: pointer; padding: 8px 20px; font-weight: bold; border-radius: 6px; }
        
        table { width: 100%; border-collapse: collapse; margin-top: 20px; font-size: 13px; }
        th, td { border: 1px solid #dee2e6; padding: 12px; text-align: left; }
        th { background-color: #1a73e8; color: white; }
        tr:hover { background-color: #f1f3f4; }
        
        .status-expired { color: #d93025; font-weight: bold; background: #fce8e6; padding: 2px 6px; border-radius: 4px; }
        .status-warning { color: #856404; font-weight: bold; background: #fff3cd; padding: 2px 6px; border-radius: 4px; }
        .status-unlimited { color: #188038; font-style: italic; font-weight: bold; }
        
        .filter-area { display: flex; gap: 10px; margin-bottom: 15px; align-items: center; background: #e8f0fe; padding: 10px; border-radius: 8px; }
    </style>
</head>
<body>
    <div class="container">
        <h2>➕ THÊM KẾT NỐI MỚI</h2>
        <form action="/add" method="POST" class="form-group">
            <input type="text" name="src_ip" placeholder="IP Nguồn" required>
            <input type="text" name="src_nat" placeholder="IP NAT Nguồn">
            <input type="text" name="src_env" placeholder="Môi trường Nguồn">
            <input type="text" name="src_name" placeholder="Tên thiết bị Nguồn">
            
            <input type="text" name="dest_ip" placeholder="IP Đích" required>
            <input type="text" name="dest_nat" placeholder="IP NAT Đích">
            <input type="text" name="dest_env" placeholder="Môi trường Đích">
            <input type="text" name="dest_name" placeholder="Tên thiết bị Đích">
            
            <input type="number" name="port" placeholder="Port" required>
            <input type="text" name="purpose" placeholder="Mục đích sử dụng" style="grid-column: span 2;">
            <input type="date" name="expiry">
            
            <button type="submit" class="btn-add">LƯU KẾT NỐI</button>
        </form>

        <hr style="margin: 30px 0; border: 0; border-top: 1px solid #eee;">

        <div style="display: flex; justify-content: space-between; align-items: center;">
            <h2>📋 DANH SÁCH KẾT NỐI</h2>
            <form action="/" method="GET" class="filter-area">
                <input type="text" name="search" placeholder="Tìm IP hoặc Tên..." value="{{search_query}}" style="width: 250px;">
                <select name="status_filter">
                    <option value="all" {{ 'selected' if status_filter == 'all' }}>Tất cả trạng thái</option>
                    <option value="expiring" {{ 'selected' if status_filter == 'expiring' }}>Sắp hết hạn/Hết hạn</option>
                </select>
                <button type="submit" style="background: #1a73e8; color: white; border: none; cursor: pointer;">Lọc dữ liệu</button>
                <a href="/" style="text-decoration: none; font-size: 13px; color: #666; margin-left: 10px;">Xóa lọc</a>
            </form>
        </div>

        <form action="/export" method="POST">
            <table>
                <thead>
                    <tr>
                        <th style="width: 40px;">Chọn</th>
                        <th>Nguồn (IP | NAT | MT | Tên)</th>
                        <th>Đích (IP | NAT | MT | Tên)</th>
                        <th>Port</th>
                        <th>Mục đích</th>
                        <th style="width: 150px;">Thời hạn</th>
                        <th>Thao tác</th>
                    </tr>
                </thead>
                <tbody>
                    {% for row in rows %}
                    <tr>
                        <td style="text-align: center;"><input type="checkbox" name="selected_ids" value="{{row.ID}}"></td>
                        <td>{{row.Source_IP}}<br><small>NAT: {{row.Source_NAT or '-'}}</small><br><small>{{row.Source_Env}} | {{row.Source_Name}}</small></td>
                        <td>{{row.Dest_IP}}<br><small>NAT: {{row.Dest_NAT or '-'}}</small><br><small>{{row.Dest_Env}} | {{row.Dest_Name}}</small></td>
                        <td><strong>{{row.Port}}</strong></td>
                        <td>{{row.Purpose}}</td>
                        <td>
                            {% if row.is_unlimited %}
                                <span class="status-unlimited">∞ Không thời hạn</span>
                            {% elif row.is_expired %}
                                <span class="status-expired">{{row.Expiry_Date}} (Hết hạn)</span>
                            {% elif row.is_near_expiry %}
                                <span class="status-warning">{{row.Expiry_Date}} (Sắp hết hạn)</span>
                            {% else %}
                                {{row.Expiry_Date}}
                            {% endif %}
                        </td>
                        <td><a href="/delete/{{row.ID}}" onclick="return confirm('Xác nhận xóa?')" style="color: #d93025; text-decoration: none;">❌ Xóa</a></td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            <div style="margin-top: 20px; text-align: right;">
                <button type="submit" class="btn-export">📥 XUẤT EXCEL THEO BIỂU MẪU</button>
            </div>
        </form>
    </div>
</body>
</html>
"""

@app.route('/')
def index():
    search = request.args.get('search', '')
    status_filter = request.args.get('status_filter', 'all')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    today = datetime.now().date()
    near_limit = today + timedelta(days=7)

    query = "SELECT * FROM ServerConnections WHERE 1=1"
    params = []

    if search:
        query += " AND (Source_IP LIKE ? OR Dest_IP LIKE ? OR Source_Name LIKE ? OR Dest_Name LIKE ?)"
        params.extend([f'%{search}%', f'%{search}%', f'%{search}%', f'%{search}%'])

    if status_filter == 'expiring':
        query += " AND Expiry_Date <= ? AND Expiry_Date <> '2999-12-31'"
        params.append(near_limit.strftime('%Y-%m-%d'))

    query += " ORDER BY Expiry_Date ASC"
    
    cursor.execute(query, params)
    columns = [column[0] for column in cursor.description]
    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    for r in rows:
        val = r['Expiry_Date']
        if isinstance(val, str):
            try: r['Expiry_Date'] = datetime.strptime(val[:10], '%Y-%m-%d').date()
            except: pass
        elif hasattr(val, 'date'):
            r['Expiry_Date'] = val.date()
        
        exp_date = r['Expiry_Date']
        r['is_unlimited'] = False
        r['is_expired'] = False
        r['is_near_expiry'] = False
        
        if exp_date and hasattr(exp_date, 'year'):
            if exp_date.year == 2999:
                r['is_unlimited'] = True
            else:
                r['is_expired'] = exp_date < today
                r['is_near_expiry'] = (today <= exp_date <= near_limit)
            
    conn.close()
    return render_template_string(HTML_TEMPLATE, rows=rows, search_query=search, status_filter=status_filter)

@app.route('/add', methods=['POST'])
def add():
    d = request.form
    expiry = d.get('expiry') or '2999-12-31'
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO ServerConnections (Source_IP, Source_NAT, Source_Env, Source_Name, Dest_IP, Dest_NAT, Dest_Env, Dest_Name, Port, Purpose, Expiry_Date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (d['src_ip'], d['src_nat'], d['src_env'], d['src_name'], d['dest_ip'], d['dest_nat'], d['dest_env'], d['dest_name'], d['port'], d['purpose'], expiry))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[!] LOI INSERT: {e}")
    return redirect('/')

@app.route('/delete/<int:id>')
def delete(id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM ServerConnections WHERE ID = ?", (id,))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[!] LOI DELETE: {e}")
    return redirect('/')

@app.route('/export', methods=['POST'])
def export():
    selected_ids = request.form.getlist('selected_ids')
    if not selected_ids: return "Vui lòng chọn ít nhất một mục!", 400
    
    try:
        conn = get_db_connection()
        placeholders = ','.join(['?'] * len(selected_ids))
        df_db = pd.read_sql(f"SELECT * FROM ServerConnections WHERE ID IN ({placeholders})", conn, params=selected_ids)
        conn.close()

        # --- CHUẨN BỊ DỮ LIỆU THEO BIỂU MẪU ---
        export_data = []
        for index, row in df_db.iterrows():
            # Xử lý ngày hết hạn
            exp_val = row['Expiry_Date']
            if isinstance(exp_val, str): exp_date_str = exp_val[:10]
            elif hasattr(exp_val, 'strftime'): exp_date_str = exp_val.strftime('%d/%m/%Y')
            else: exp_date_str = str(exp_val)
            
            if "2999" in exp_date_str: exp_date_str = "Không thời hạn"

            export_data.append({
                "Stt": index + 1,
                "IP Nguồn": row['Source_IP'],
                "Source_Name": row['Source_Name'],
                "Môi trường Nguồn": row['Source_Env'],
                "Dest_NAT": row['Dest_NAT'],
                "IP Đích": row['Dest_IP'],
                "Dest_Name": row['Dest_Name'],
                "Môi trường Đích": row['Dest_Env'],
                "Port": row['Port'],
                "Mục đích sử dụng": row['Purpose'],
                "Thời hạn sử dụng": exp_date_str
            })

        # Tạo DataFrame cho phần thân dữ liệu
        df_body = pd.DataFrame(export_data)

        # --- TẠO FILE EXCEL VỚI HEADER BIỂU MẪU ---
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            # Tạo header trống để chèn tiêu đề
            header_rows = [
                ["BIỂU MẪU NỘI DUNG YÊU CẦU HỖ TRỢ MỞ KẾT NỐI (FIREWALL RULE)"],
                [""], [""], [""]
            ]
            pd.DataFrame(header_rows).to_excel(writer, index=False, header=False, startrow=0)
            
            # Ghi dữ liệu chính bắt đầu từ dòng 5 (index 4)
            df_body.to_excel(writer, index=False, startrow=4)
            
            # Tùy chỉnh độ rộng cột (Optional)
            worksheet = writer.sheets['Sheet1']
            worksheet.column_dimensions['B'].width = 15
            worksheet.column_dimensions['F'].width = 15
            worksheet.column_dimensions['J'].width = 30
            worksheet.column_dimensions['K'].width = 15

        output.seek(0)
        filename = f"Firewall_Rule_Export_{datetime.now().strftime('%Y%m%d')}.xlsx"
        
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        return f"Lỗi xuất Excel: {str(e)}"

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)