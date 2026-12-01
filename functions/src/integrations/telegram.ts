// Telegram Bot API: alert with inline "Lock now" / "It was me" buttons (Figure 25).
export async function telegramSend(token: string, chatId: string, html: string, alertId: string): Promise<boolean> {
  const r = await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      chat_id: chatId, text: html, parse_mode: "HTML",
      reply_markup: { inline_keyboard: [[{ text: "🔒 Lock now", callback_data: `lock:${alertId}` },
                                         { text: "✅ It was me", callback_data: `mine:${alertId}` }]] },
    }),
  });
  return r.ok;
}
