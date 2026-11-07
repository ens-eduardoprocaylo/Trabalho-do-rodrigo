(() => {
  const cfg = window.EVENTOCHECK_SCANNER;
  const result = document.getElementById('result');
  const manual = document.getElementById('manual-form');
  const start = document.getElementById('start-camera');
  const stop = document.getElementById('stop-camera');
  const input = document.getElementById('code-input');
  let camera = null, busy = false, lastCode = '', lastScanAt = 0;

  function render(status, heading, message) {
    result.className = `scan-result scan-${status}`;
    result.replaceChildren();
    const badge = document.createElement('div'); badge.className = 'scan-result-icon';
    badge.textContent = status === 'success' ? '✓' : status === 'error' ? '!' : '⌁';
    const h = document.createElement('h3'); h.textContent = heading;
    const p = document.createElement('p'); p.textContent = message;
    result.append(badge, h, p);
  }

  async function checkin(code) {
    const now = Date.now();
    if (busy || (code === lastCode && now - lastScanAt < 60000)) return;
    busy = true; lastCode = code; lastScanAt = now;
    render('idle', 'Validando ingresso...', 'Conferindo a inscrição no sistema.');
    try {
      const res = await fetch('/api/admin/checkin', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': cfg.csrf },
        body: JSON.stringify({ evento_id: cfg.eventId, codigo: code.trim() })
      });
      const data = await res.json();
      if (res.ok) {
        const notification = data.mensagem_bot === 'enviada' ? 'Boas-vindas enviadas pelo Telegram.'
          : data.mensagem_bot === 'pendente' ? 'Entrada registrada; Telegram não conectado.'
          : 'Entrada registrada; envio pelo Telegram falhou.';
        render('success', `Bem-vindo(a), ${data.nome}!`, `Check-in confirmado. ${notification}`);
        input.value = '';
      } else {
        if (res.status !== 409) lastCode = '';
        render('error', res.status === 409 ? 'Ingresso já utilizado' : 'Não foi possível validar', data.error || 'Tente novamente.');
      }
    } catch (_) { lastCode = ''; render('error', 'Erro de conexão', 'Confira a internet e tente novamente.'); }
    finally { busy = false; }
  }

  manual.addEventListener('submit', (e) => { e.preventDefault(); checkin(input.value); });
  start.addEventListener('click', async () => {
    if (!window.Html5Qrcode) { render('error', 'Biblioteca indisponível', 'Verifique a internet ou digite o código manualmente.'); return; }
    start.disabled = true;
    try {
      camera = new Html5Qrcode('reader');
      await camera.start({ facingMode: 'environment' }, { fps: 10, qrbox: { width: 230, height: 230 } },
        decoded => { checkin(decoded); }, () => {});
      start.hidden = true; stop.hidden = false;
    } catch (_) {
      camera = null;
      render('error', 'Câmera não disponível', 'Permita o acesso à câmera. Use localhost ou um site HTTPS.');
      start.disabled = false;
    }
  });
  stop.addEventListener('click', async () => {
    if (camera) { try { await camera.stop(); await camera.clear(); } catch (_) {} camera = null; }
    stop.hidden = true; start.hidden = false; start.disabled = false;
  });
})();
