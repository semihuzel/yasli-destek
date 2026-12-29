export class ApiHatasi extends Error {
  constructor(mesaj, kod) { super(mesaj); this.kod = kod; }
}

/** kod === 0: sunucuya ulaşılamadı. */
export async function api(yontem, yol, govde) {
  let y;
  try {
    y = await fetch(`/api${yol}`, {
      method: yontem,
      headers: yontem === 'GET' ? {} : { 'Content-Type': 'application/json' },
      body: yontem === 'GET' ? undefined : JSON.stringify(govde ?? {}),
      signal: AbortSignal.timeout(10000),
    });
  } catch {
    throw new ApiHatasi('İnternet bağlantısı yok. Bağlantınızı kontrol edin.', 0);
  }
  const v = await y.json().catch(() => null);
  if (!y.ok) throw new ApiHatasi(v?.hata || 'Sunucu yanıt vermedi. Tekrar deneyin.', y.status);
  return v;
}

export const depo = {
  al(ad, yok = null) { try { return JSON.parse(localStorage.getItem(`yd.${ad}`)) ?? yok; } catch { return yok; } },
  yaz(ad, v) { localStorage.setItem(`yd.${ad}`, JSON.stringify(v)); },
  temizle() { Object.keys(localStorage).filter((k) => k.startsWith('yd.')).forEach((k) => localStorage.removeItem(k)); },
};
