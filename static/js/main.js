document.addEventListener('DOMContentLoaded', () => {
    const streamImg = document.getElementById('stream');
    const placeholder = document.getElementById('placeholder-msg');
    const feedbackText = document.getElementById('feedback-text');
    const btnCheck = document.getElementById('btn-check');
    const btnRelease = document.getElementById('btn-release');
    const btnSnapshot = document.getElementById('btn-snapshot');
    const statusDot = document.getElementById('status-dot');
    const statusText = document.getElementById('status-text');

    function setUIActive(active, message = '') {
        if (active) {
            placeholder.classList.add('hidden');
            streamImg.classList.remove('hidden');
            if (!streamImg.src.includes('/video_feed')) {
                streamImg.src = '/video_feed?' + Date.now();
            }
            btnCheck.classList.add('hidden');
            btnRelease.classList.remove('hidden');
            btnSnapshot.classList.remove('hidden');

            statusDot.className = 'dot';
            statusText.textContent = 'Live (1280x720)';
        } else {
            streamImg.src = '';
            streamImg.classList.add('hidden');
            placeholder.classList.remove('hidden');
            placeholder.classList.remove('error');
            feedbackText.textContent = message || 'Webcam in standby (risorsa libera sul PC remoto)';

            btnCheck.classList.remove('hidden');
            btnRelease.classList.add('hidden');
            btnSnapshot.classList.add('hidden');

            statusDot.className = 'dot idle';
            statusText.textContent = 'In standby';
        }
    }

    btnCheck.addEventListener('click', async () => {
        btnCheck.disabled = true;
        btnCheck.textContent = 'Verifica in corso...';

        try {
            const res = await fetch('/api/camera/start', { method: 'POST' });
            if (res.status === 401) {
                window.location.href = '/login';
                return;
            }
            const data = await res.json();

            if (data.success) {
                setUIActive(true);
            } else {
                setUIActive(false, data.message);
                placeholder.classList.add('error');
                statusDot.className = 'dot busy';
                statusText.textContent = 'Occupata';
            }
        } catch {
            setUIActive(false, 'Errore di comunicazione con il PC remoto');
        } finally {
            btnCheck.disabled = false;
            btnCheck.textContent = 'Controlla e Avvia Webcam';
        }
    });

    btnRelease.addEventListener('click', async () => {
        await fetch('/api/camera/stop', { method: 'POST' });
        setUIActive(false, 'Webcam rilasciata manualmente');
    });

    btnSnapshot.addEventListener('click', () => {
        if (!streamImg.naturalWidth) return;
        const canvas = document.createElement('canvas');
        canvas.width = streamImg.naturalWidth;
        canvas.height = streamImg.naturalHeight;
        canvas.getContext('2d').drawImage(streamImg, 0, 0);

        const link = document.createElement('a');
        link.download = `snapshot_${Date.now()}.jpg`;
        link.href = canvas.toDataURL('image/jpeg');
        link.click();
    });

    async function syncStatus() {
        try {
            const res = await fetch('/api/status');
            if (res.status === 401) {
                window.location.href = '/login';
                return;
            }
            const data = await res.json();
            if (data.active && streamImg.classList.contains('hidden')) {
                setUIActive(true);
            } else if (!data.active && !streamImg.classList.contains('hidden')) {
                setUIActive(false, 'Stream terminato o webcam scollegata');
            }
        } catch {
            statusDot.className = 'dot offline';
            statusText.textContent = 'Server offline';
        }
    }

    syncStatus();
    setInterval(syncStatus, 3000);
});