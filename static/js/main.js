document.addEventListener('DOMContentLoaded', () => {
    const csrf = document.querySelector('meta[name="csrf-token"]')?.content || '';

    // Mobile nav
    const menuToggle = document.getElementById('menuToggle');
    const navMenu = document.getElementById('navMenu');
    if (menuToggle && navMenu) {
        menuToggle.addEventListener('click', () => {
            navMenu.classList.toggle('active');
            menuToggle.innerHTML = navMenu.classList.contains('active') ? '&times;' : '&#9776;';
        });
    }

    // Password visibility toggle
    const tpb = document.getElementById('togglePassword');
    const pw = document.getElementById('password');
    if (tpb && pw) tpb.addEventListener('click', () => {
        pw.type = pw.type === 'password' ? 'text' : 'password';
    });

    // Confirm dialogs for destructive forms
    document.querySelectorAll('form[data-confirm]').forEach(f =>
        f.addEventListener('submit', e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));

    // Disable button + show text while a slow request (AI) runs
    document.querySelectorAll('button[data-loading]').forEach(b =>
        b.form?.addEventListener('submit', () => { b.disabled = true; b.textContent = b.dataset.loading; }));

    // AJAX upload from the checklist: client-side checks, then reload to show the new status
    document.querySelectorAll('.ajax-upload-form').forEach(form => {
        form.addEventListener('submit', async e => {
            e.preventDefault();
            const input = form.querySelector('input[type=file]');
            const status = form.querySelector('.upload-status');
            const btn = form.querySelector('button');
            const file = input.files[0];
            if (!file) return;
            if (file.size > 10 * 1024 * 1024) { status.textContent = 'File is larger than 10 MB.'; return; }
            btn.disabled = true; status.textContent = 'Uploading...';
            try {
                const res = await fetch(form.action, {
                    method: 'POST', body: new FormData(form),
                    headers: { 'X-Requested-With': 'fetch', 'X-CSRF-Token': csrf },
                });
                const data = await res.json().catch(() => ({}));
                if (res.ok && data.ok) { location.reload(); return; }
                status.textContent = data.error || 'Upload failed.';
            } catch { status.textContent = 'Network error. Try again.'; }
            btn.disabled = false;
        });
    });

    // "Ask about this process" mini chat
    const card = document.getElementById('askCard');
    if (card) {
        const log = document.getElementById('askLog');
        const form = document.getElementById('askForm');
        const input = document.getElementById('askInput');
        const add = (text, who) => {
            const d = document.createElement('div');
            d.className = 'ask-msg ' + who;
            d.textContent = text;          // textContent: AI output is never inserted as HTML
            log.appendChild(d); log.scrollTop = log.scrollHeight;
            return d;
        };
        form.addEventListener('submit', async e => {
            e.preventDefault();
            const q = input.value.trim();
            if (!q) return;
            add(q, 'me'); input.value = '';
            const pending = add('Thinking...', 'bot');
            try {
                const res = await fetch(card.dataset.url, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
                    body: JSON.stringify({ question: q }),
                });
                const data = await res.json();
                pending.textContent = data.ok ? data.answer : (data.error || 'Something went wrong.');
            } catch { pending.textContent = 'Network error. Try again.'; }
        });
    }
});
