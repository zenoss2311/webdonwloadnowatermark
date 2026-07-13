import os
import re
import time
import threading
import uuid
import glob
from flask import Flask, render_template, request, send_file, jsonify
import yt_dlp

app = Flask(__name__)
app.config['SECRET_KEY'] = 'xso-super-secret'
DOWNLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'downloads')
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

# Dictionary status download: {job_id: {progress, status, message, file}}
download_status = {}

def download_video(url, output_path, job_id, platform):
    """Proses download di thread terpisah."""
    try:
        download_status[job_id] = {
            'progress': 0,
            'status': 'downloading',
            'message': 'Menganalisis URL...'
        }

        timestamp = int(time.time())
        # Template nama file: XSO_timestamp_judul_video
        output_template = os.path.join(output_path, f"XSO_{timestamp}_%(title)s.%(ext)s")

        ydl_opts = {
            'outtmpl': output_template,
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': False,
            'merge_output_format': 'mp4',
            'postprocessors': [{
                'key': 'FFmpegVideoConvertor',
                'preferedformat': 'mp4',
            }],
            'extractor_args': {
                'tiktok': {'no_watermark': ['1']},
                'instagram': {'video_codec': ['h264']}
            },
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            },
            'progress_hooks': [lambda d: progress_hook(d, job_id)],
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            download_status[job_id]['message'] = 'Mulai download...'
            ydl.download([url])

        # Cari file hasil download dengan pola prefix
        pattern = os.path.join(output_path, f"XSO_{timestamp}_*")
        files = glob.glob(pattern)
        # Cari yang memiliki ekstensi video (mp4, mkv, webm, dll)
        video_exts = ['.mp4', '.mkv', '.webm', '.avi']
        latest_file = None
        for f in files:
            if any(f.lower().endswith(ext) for ext in video_exts):
                latest_file = f
                break
        # Jika tidak ketemu, ambil file pertama yang cocok
        if not latest_file and files:
            latest_file = files[0]

        if latest_file and os.path.exists(latest_file):
            download_status[job_id]['status'] = 'done'
            download_status[job_id]['progress'] = 100
            download_status[job_id]['message'] = 'Selesai!'
            download_status[job_id]['file'] = latest_file
        else:
            raise Exception("File hasil download tidak ditemukan.")

    except Exception as e:
        download_status[job_id]['status'] = 'error'
        download_status[job_id]['message'] = str(e)
        download_status[job_id]['progress'] = 0

def progress_hook(d, job_id):
    """Hook untuk update progress secara real-time."""
    try:
        if d['status'] == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate')
            if total:
                pct = (d['downloaded_bytes'] / total) * 100
                download_status[job_id]['progress'] = min(pct, 100)
            speed = d.get('speed')
            if speed:
                speed_mb = speed / 1024 / 1024
                download_status[job_id]['message'] = f"Mendownload... {speed_mb:.2f} MB/s"
        elif d['status'] == 'finished':
            download_status[job_id]['progress'] = 100
            download_status[job_id]['message'] = 'Memproses finalisasi...'
        elif d['status'] == 'error':
            download_status[job_id]['status'] = 'error'
            download_status[job_id]['message'] = 'Error saat proses download'
    except Exception:
        # Abaikan error di hook agar tidak menggagalkan thread utama
        pass

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/download', methods=['POST'])
def start_download():
    url = request.form.get('url', '').strip()
    platform = request.form.get('platform', '').strip()

    if not url:
        return jsonify({'error': 'URL tidak boleh kosong'}), 400

    # Validasi URL sesuai platform yang dipilih
    if platform == 'tiktok' and 'tiktok.com' not in url.lower():
        return jsonify({'error': 'URL bukan TikTok, padahal Anda memilih platform TikTok'}), 400
    if platform == 'instagram' and 'instagram.com' not in url.lower():
        return jsonify({'error': 'URL bukan Instagram, padahal Anda memilih platform Instagram'}), 400
    # Jika platform tidak dikirim, auto-detect (fallback)
    if not platform:
        if 'tiktok.com' in url.lower():
            platform = 'tiktok'
        elif 'instagram.com' in url.lower():
            platform = 'instagram'
        else:
            return jsonify({'error': 'URL tidak dikenali. Hanya support TikTok & Instagram.'}), 400

    # Buat job ID unik
    job_id = uuid.uuid4().hex

    # Jalankan download di thread terpisah
    thread = threading.Thread(
        target=download_video,
        args=(url, DOWNLOAD_FOLDER, job_id, platform)
    )
    thread.daemon = True
    thread.start()

    return jsonify({'job_id': job_id, 'message': 'Download dimulai'})

@app.route('/status/<job_id>')
def get_status(job_id):
    status = download_status.get(job_id)
    if not status:
        return jsonify({'error': 'Job ID tidak ditemukan'}), 404

    # Jika sudah selesai, kirimkan nama file
    if status.get('status') == 'done' and 'file' in status:
        return jsonify({
            'status': 'done',
            'progress': 100,
            'message': 'Siap diunduh',
            'file': os.path.basename(status['file'])
        })

    return jsonify({
        'status': status.get('status', 'downloading'),
        'progress': status.get('progress', 0),
        'message': status.get('message', '')
    })

@app.route('/getfile/<filename>')
def get_file(filename):
    file_path = os.path.join(DOWNLOAD_FOLDER, filename)
    if not os.path.exists(file_path):
        return 'File tidak ditemukan', 404

    # Kirim file sebagai attachment (otomatis download)
    return send_file(file_path, as_attachment=True)

if __name__ == '__main__':
    # debug=True untuk development, ganti False untuk production
    app.run(debug=True, host='0.0.0.0', port=5000)