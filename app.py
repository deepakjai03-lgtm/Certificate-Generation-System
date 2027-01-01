from flask import Flask, render_template, request, redirect, url_for, session, send_file
from io import BytesIO
from uuid import uuid4
import sqlite3
import qrcode
import os

from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

app = Flask(__name__)
app.secret_key = "certificate-project-local-key"

DATABASE = "certificates.db"

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"


# DATABASE CONNECTION
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# CREATE DATABASE TABLE
def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS certificates (
            certificate_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            register TEXT NOT NULL,
            course TEXT NOT NULL,
            date TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


init_db()


# HOME PAGE
@app.route('/')
def home():
    return render_template('index.html')


# ADMIN LOGIN PAGE
@app.route('/admin')
def admin():
    return render_template('login.html')


# LOGIN
@app.route('/login', methods=['POST'])
def login():

    username = request.form.get('username')
    password = request.form.get('password')

    if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
        session['admin_logged_in'] = True
        return redirect(url_for('dashboard'))

    return render_template(
        'login.html',
        error="Invalid username or password"
    )


# ADMIN DASHBOARD
@app.route('/dashboard')
def dashboard():

    if not session.get('admin_logged_in'):
        return redirect(url_for('admin'))

    return render_template('dashboard.html')


# GENERATE CERTIFICATE
@app.route('/generate', methods=['GET', 'POST'])
def generate():

    if not session.get('admin_logged_in'):
        return redirect(url_for('admin'))

    if request.method == 'POST':

        student_name = request.form.get('student_name', '').strip()
        register_number = request.form.get('register_number', '').strip()
        course = request.form.get('course', '').strip()
        certificate_date = request.form.get('date', '').strip()

        if not all([student_name, register_number, course, certificate_date]):
            return "Please fill in all certificate details."

        certificate_id = "CERT-" + uuid4().hex[:8].upper()

        # SAVE CERTIFICATE IN DATABASE
        conn = get_db()

        conn.execute("""
            INSERT INTO certificates
            (certificate_id, name, register, course, date)
            VALUES (?, ?, ?, ?, ?)
        """, (
            certificate_id,
            student_name,
            register_number,
            course,
            certificate_date
        ))

        conn.commit()
        conn.close()

        # CREATE PDF
        pdf_buffer = BytesIO()
        pdf = canvas.Canvas(pdf_buffer)

        pdf.setTitle("Student Certificate")

        pdf.setFont("Helvetica-Bold", 26)
        pdf.drawCentredString(306, 750, "CERTIFICATE")

        pdf.setFont("Helvetica", 14)
        pdf.drawCentredString(306, 700, "This is to certify that")

        pdf.setFont("Helvetica-Bold", 22)
        pdf.drawCentredString(306, 660, student_name)

        pdf.setFont("Helvetica", 14)
        pdf.drawCentredString(
            306, 620,
            "has successfully completed the course"
        )

        pdf.setFont("Helvetica-Bold", 18)
        pdf.drawCentredString(306, 580, course)

        pdf.setFont("Helvetica", 12)
        pdf.drawString(60, 120, "Register Number: " + register_number)
        pdf.drawString(60, 95, "Date: " + certificate_date)
        pdf.drawString(60, 70, "Certificate ID: " + certificate_id)

        # QR CODE WITH VERIFICATION LINK
        verification_url = request.url_root.rstrip('/') + url_for(
            'verify',
            certificate_id=certificate_id
        )

        qr = qrcode.make(verification_url)

        qr_buffer = BytesIO()
        qr.save(qr_buffer, format="PNG")
        qr_buffer.seek(0)

        pdf.drawImage(
            ImageReader(qr_buffer),
            450, 60,
            width=90,
            height=90
        )

        pdf.save()
        pdf_buffer.seek(0)

        return send_file(
            pdf_buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=certificate_id + '.pdf'
        )

    return render_template('generate.html')


# VERIFY CERTIFICATE
@app.route('/verify', methods=['GET', 'POST'])
def verify():

    certificate_id = ""

    if request.method == 'POST':
        certificate_id = request.form.get(
            'certificate_id', ''
        ).strip().upper()

    else:
        certificate_id = request.args.get(
            'certificate_id', ''
        ).strip().upper()

    details = None
    searched = bool(certificate_id)

    if searched:

        conn = get_db()

        details = conn.execute(
            "SELECT * FROM certificates WHERE certificate_id = ?",
            (certificate_id,)
        ).fetchone()

        conn.close()

    return render_template(
        'verify.html',
        details=details,
        searched=searched
    )


# LOGOUT
@app.route('/logout')
def logout():

    session.clear()

    return redirect(url_for('home'))


# RUN APPLICATION
if __name__ == '__main__':
    app.run(debug=True)