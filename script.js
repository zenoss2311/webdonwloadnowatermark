document.addEventListener('DOMContentLoaded', function() {
    const form = document.getElementById('download-form');
    const urlInput = document.getElementById('url-input');
    const downloadBtn = document.getElementById('download-btn');
    const progressContainer = document.getElementById('progress-container');
    const progressFill = document.getElementById('progress-fill');
    const progressMsg = document.getElementById('progress-message');
    const logContainer = document.getElementById('log-container');
    const logArea = document.getElementById('log-area');
    const toast = document.getElementById('toast');

    let pollInterval = null;
    let currentJobId = null;

    function showToast(message, isError = false) {
        toast.textContent = message;
        toast.className = 'toast';
        if (isError) toast.classList.add('error');
        toast.classList.add('show');
        clearTimeout(toast._hideTimer);
        toast._hideTimer = setTimeout(() => {
            toast.classList.remove('show');
        }, 4000);
    }

    function updateProgress(data) {
        progressFill.style.width = data.progress + '%';
        progressMsg.textContent = data.message;

        if (data.status === 'done') {
            downloadBtn.disabled = false;
            downloadBtn.textContent = '⬇ DOWNLOAD SEKARANG';
            progressMsg.textContent = '✅ Selesai! Mengunduh file...';
            // Trigger download file
            window.location.href = '/getfile/' + data.file;
            showToast('✅ Download berhasil! File akan diunduh.');
            clearInterval(pollInterval);
            // Sembunyikan progress setelah beberapa detik
            setTimeout(() => {
                progressContainer.style.display = 'none';
                logContainer.style.display = 'none';
            }, 3000);
        } else if (data.status === 'error') {
            downloadBtn.disabled = false;
            downloadBtn.textContent = '⬇ DOWNLOAD SEKARANG';
            showToast('❌ Error: ' + data.message, true);
            clearInterval(pollInterval);
        }
    }

    async function pollStatus(jobId) {
        try {
            const res = await fetch(`/status/${jobId}`);
            const data = await res.json();
            if (data.error) {
                showToast(data.error, true);
                clearInterval(pollInterval);
                downloadBtn.disabled = false;
                downloadBtn.textContent = '⬇ DOWNLOAD SEKARANG';
                return;
            }
            updateProgress(data);
            // Tampilkan log tambahan (selain kecepatan)
            if (data.message && !data.message.includes('MB/s')) {
                logArea.textContent += data.message + '\n';
                logArea.scrollTop = logArea.scrollHeight;
            }
        } catch (err) {
            showToast('Gagal mengambil status download', true);
            clearInterval(pollInterval);
            downloadBtn.disabled = false;
            downloadBtn.textContent = '⬇ DOWNLOAD SEKARANG';
        }
    }

    form.addEventListener('submit', async function(e) {
        e.preventDefault();
        const url = urlInput.value.trim();
        if (!url) {
            showToast('Masukkan URL terlebih dahulu!', true);
            return;
        }

        // Ambil platform yang dipilih user
        const platform = document.querySelector('input[name="platform"]:checked').value;

        // Disable tombol
        downloadBtn.disabled = true;
        downloadBtn.textContent = '⏳ Memproses...';

        // Reset & tampilkan UI progress
        progressContainer.style.display = 'block';
        logContainer.style.display = 'block';
        progressFill.style.width = '0%';
        progressMsg.textContent = 'Mengirim permintaan...';
        logArea.textContent = '';

        const formData = new FormData();
        formData.append('url', url);
        formData.append('platform', platform); // Kirim platform

        try {
            const res = await fetch('/download', {
                method: 'POST',
                body: formData
            });
            const data = await res.json();
            if (data.error) {
                showToast(data.error, true);
                downloadBtn.disabled = false;
                downloadBtn.textContent = '⬇ DOWNLOAD SEKARANG';
                progressContainer.style.display = 'none';
                logContainer.style.display = 'none';
                return;
            }
            currentJobId = data.job_id;
            progressMsg.textContent = 'Download dimulai...';
            // Mulai polling status setiap 1 detik
            if (pollInterval) clearInterval(pollInterval);
            pollInterval = setInterval(() => pollStatus(currentJobId), 1000);
        } catch (err) {
            showToast('Gagal memulai download', true);
            downloadBtn.disabled = false;
            downloadBtn.textContent = '⬇ DOWNLOAD SEKARANG';
            progressContainer.style.display = 'none';
            logContainer.style.display = 'none';
        }
    });
});