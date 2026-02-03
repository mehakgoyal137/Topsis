from flask import Flask, request, render_template_string, flash, redirect
import pandas as pd
import numpy as np
import smtplib
from email.message import EmailMessage
import io

app = Flask(__name__)
app.secret_key = "super_secret_key"

# Sender credentials (set before running)
SENDER_EMAIL = "mgoyal2_be23@thapar.edu"
SENDER_PASSWORD = "qdesqbknmrhoivlk"

# HTML form template
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>TOPSIS Final</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 600px; margin: 40px auto; padding: 20px; background: #f8f9fa; }
        .container { background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
        h2 { text-align: center; color: #333; margin-bottom: 20px; }
        input, button { width: 100%; padding: 12px; margin: 8px 0; box-sizing: border-box; border-radius: 5px; border: 1px solid #ccc; }
        button { background-color: #007bff; color: white; border: none; font-weight: bold; cursor: pointer; }
        button:hover { background-color: #0056b3; }
        .alert { padding: 15px; margin-bottom: 20px; border-radius: 5px; font-size: 14px; }
        .success { background-color: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
        .error { background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
        label { font-weight: bold; font-size: 14px; }
    </style>
</head>
<body>
    <div class="container">
        <h2>TOPSIS Calculator</h2>
        
        {% with messages = get_flashed_messages(with_categories=true) %}
          {% if messages %}
            {% for category, message in messages %}
              <div class="alert {{ category }}">{{ message }}</div>
            {% endfor %}
          {% endif %}
        {% endwith %}

        <form method="POST" enctype="multipart/form-data">
            <label>Upload CSV File</label>
            <input type="file" name="file" required accept=".csv">
            
            <label>Weights (e.g., 1,1,1,1)</label>
            <input type="text" name="weights" placeholder="1,1,1,1" required>
            
            <label>Impacts (e.g., +,+,-,+)</label>
            <input type="text" name="impacts" placeholder="+,+,-,+" required>
            
            <label>Email ID</label>
            <input type="email" name="email" placeholder="name@example.com" required>
            
            <button type="submit">Submit & Process</button>
        </form>
    </div>
</body>
</html>
"""

# Process TOPSIS
def process_topsis(df, weights_str, impacts_str, user_email):
    try:
        # Clean data
        if len(df.columns) < 2:
            return "Error: CSV must have at least 2 columns."
        id_col = df.iloc[:, 0]
        data_part = df.iloc[:, 1:]
        numeric_df = data_part.apply(pd.to_numeric, errors='coerce')
        valid_data = numeric_df.dropna(axis=1)
        if valid_data.shape[1] == 0:
            return "Error: No valid numeric columns found for calculation."
            
        # Validate input
        weights = [float(w) for w in weights_str.split(',')]
        impacts = impacts_str.split(',')
        if len(weights) != valid_data.shape[1]:
            return f"Error: You entered {len(weights)} weights, but valid numeric columns are {valid_data.shape[1]}. (Columns used: {list(valid_data.columns)})"
            
        if len(impacts) != valid_data.shape[1]:
            return f"Error: You entered {len(impacts)} impacts, but valid numeric columns are {valid_data.shape[1]}."

        if not all(i in ['+', '-'] for i in impacts):
            return "Error: Impacts must be only '+' or '-'."

        # Compute TOPSIS
        data_matrix = valid_data.values
        rss = np.sqrt(np.sum(data_matrix**2, axis=0))
        rss[rss == 0] = 1
        normalized = data_matrix / rss
        weighted = normalized * weights
        best = []
        worst = []
        for i in range(len(impacts)):
            if impacts[i] == '+':
                best.append(np.max(weighted[:, i]))
                worst.append(np.min(weighted[:, i]))
            else:
                best.append(np.min(weighted[:, i]))
                worst.append(np.max(weighted[:, i]))
                
        # Compute scores
        dist_best = np.sqrt(np.sum((weighted - best)**2, axis=1))
        dist_worst = np.sqrt(np.sum((weighted - worst)**2, axis=1))
        total_dist = dist_best + dist_worst
        scores = np.divide(dist_worst, total_dist, out=np.zeros_like(dist_worst), where=total_dist!=0)
        result_df = df.copy()
        result_df['Topsis Score'] = scores
        result_df['Rank'] = result_df['Topsis Score'].rank(ascending=False).astype(int)
        # Send results
        msg = EmailMessage()
        msg['Subject'] = 'TOPSIS Result File'
        msg['From'] = SENDER_EMAIL
        msg['To'] = user_email
        msg.set_content(f'Success! Processed {valid_data.shape[1]} criteria columns.\nPlease find attached result.')
        
        # Attach CSV
        csv_buffer = io.StringIO()
        result_df.to_csv(csv_buffer, index=False)
        msg.add_attachment(csv_buffer.getvalue().encode('utf-8'), maintype='text', subtype='csv', filename='result.csv')
        
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
            smtp.login(SENDER_EMAIL, SENDER_PASSWORD)
            smtp.send_message(msg)
            
        return "Success"

    except Exception as e:
        return f"System Error: {str(e)}"

# ==========================================
# Server routes
# ==========================================
@app.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        file = request.files.get('file')
        weights = request.form.get('weights')
        impacts = request.form.get('impacts')
        email = request.form.get('email')
        
        if not all([file, weights, impacts, email]):
            flash("Please fill all fields.", "error")
            return redirect('/')
            
        try:
            # Try reading with default utf-8, fallback to latin-1
            # Read CSV (utf-8; fallback latin-1)
            try:
                df = pd.read_csv(file)
            except UnicodeDecodeError:
                file.seek(0)
                df = pd.read_csv(file, encoding='latin-1')
                
            status = process_topsis(df, weights, impacts, email)
            
            if status == "Success":
                flash(f"Result sent to {email} successfully!", "success")
            else:
                flash(status, "error")
                
        except Exception as e:
            flash(f"File Error: {str(e)}", "error")
            
        return redirect('/')
        
    return render_template_string(HTML_TEMPLATE)

if __name__ == '__main__':
    print("--------------------------------------------------")
    print(" FINAL APP STARTED: http://127.0.0.1:5000 ")
    print("--------------------------------------------------")
    app.run(debug=True)