// content.js — Observa subtítulos en vivo en Microsoft Teams y Google Meet
// y envía eventos deduplicados {ts, epoch, platform, speaker, text} a Casa Z.
(() => {
  const host = location.hostname;
  const platform = host.includes("teams.") ? "teams" : host.includes("meet.google.com") ? "meet" : "web";

  // Último texto enviado por clave (para no saturar mientras la frase se va escribiendo)
  const pending = new Map(); // key -> { speaker, text, timer }
  const sentRecent = new Map(); // "speaker|text" -> epochMs

  function clean(s) {
    return (s || "").replace(/\s+/g, " ").trim();
  }

  function flushKey(key) {
    const item = pending.get(key);
    if (!item) return;
    pending.delete(key);
    const sig = `${item.speaker}|${item.text}`;
    const now = Date.now();
    if (sentRecent.has(sig) && now - sentRecent.get(sig) < 15000) return;
    sentRecent.set(sig, now);
    // Limpiar caché vieja
    if (sentRecent.size > 300) {
      for (const [k, t] of sentRecent.entries()) {
        if (now - t > 60000) sentRecent.delete(k);
      }
    }
    try {
      chrome.runtime.sendMessage({
        type: "casa_z_caption",
        payload: {
          ts: new Date().toISOString(),
          epoch: now / 1000,
          platform,
          speaker: item.speaker,
          text: item.text,
        },
      });
    } catch (_) {
      // Contexto de extensión recargado
    }
  }

  function schedule(key, speaker, text) {
    const spk = clean(speaker) || "Desconocido";
    const txt = clean(text);
    if (!txt || txt.length < 2) return;
    const prev = pending.get(key);
    if (prev && prev.speaker === spk && prev.text === txt) return;
    if (prev && prev.timer) clearTimeout(prev.timer);
    const timer = setTimeout(() => flushKey(key), 1200);
    pending.set(key, { speaker: spk, text: txt, timer });
  }

  function scanTeams() {
    // Teams v2 usa data-tid="author" y data-tid="closed-caption-text"
    const items = document.querySelectorAll(
      '[data-tid="closed-caption-renderer-item"], [data-tid="closed-caption-v2-window-wrapper"] [class*="ChatMessage"], .fui-ChatMessageCompact'
    );
    items.forEach((el, idx) => {
      const spkEl = el.querySelector('[data-tid="author"], .ui-chat__message__author, [class*="author"]');
      const txtEl = el.querySelector('[data-tid="closed-caption-text"], .ui-chat__message__content, [class*="caption-text"]');
      if (txtEl) {
        const spk = spkEl ? spkEl.textContent : "Desconocido";
        const key = el.getAttribute("data-mid") || `teams-${idx}-${clean(spk)}`;
        schedule(key, spk, txtEl.textContent);
      }
    });
  }

  function scanMeet() {
    // Google Meet: región de subtítulos con bloques (nombre + texto)
    const region =
      document.querySelector('[role="region"][aria-label*="Subt"]') ||
      document.querySelector('[role="region"][aria-label*="Caption"]') ||
      document.querySelector('div[jsname="dsyhDe"]');
    if (!region) return;

    // Bloques de hablante en Meet (clases históricas y actuales)
    const blocks = region.querySelectorAll('.nMcdL, .TBMuR, [jsname="YSxPC"]');
    if (blocks.length > 0) {
      blocks.forEach((blk, idx) => {
        const spkEl = blk.querySelector('.NWpY1d, .zs7s8d, .KcIKyf');
        const txtEl = blk.querySelector('.ygicle, .VbkSUe, .iTTPOb, [jsname="tgaKEf"]');
        if (txtEl) {
          const spk = spkEl ? spkEl.textContent : "Desconocido";
          schedule(`meet-${idx}-${clean(spk)}`, spk, txtEl.textContent);
        }
      });
      return;
    }

    // Fallback genérico dentro de la región de subtítulos
    const lines = clean(region.innerText).split("\n").filter(Boolean);
    if (lines.length >= 2) {
      const spk = lines[lines.length - 2];
      const txt = lines[lines.length - 1];
      schedule(`meet-fb-${spk}`, spk, txt);
    }
  }

  function scan() {
    if (platform === "teams") scanTeams();
    else if (platform === "meet") scanMeet();
  }

  let throttle = null;
  const obs = new MutationObserver(() => {
    if (throttle) return;
    throttle = setTimeout(() => {
      throttle = null;
      scan();
    }, 350);
  });

  obs.observe(document.body, { childList: true, subtree: true, characterData: true });
  setInterval(scan, 2000);
})();
