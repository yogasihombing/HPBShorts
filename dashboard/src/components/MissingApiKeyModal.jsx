import React from 'react';
import { Check, AlertTriangle } from 'lucide-react';
import { encrypt } from '../hooks/useApiKeys';

export default function MissingApiKeyModal({
  showKeyModal, setShowKeyModal,
  aiProvider,
  apiKey, openaiKey, qwenKey,
  setApiKey, setOpenaiKeyDraft, setOpenaiKey, setQwenKeyDraft, setQwenKey,
  setActiveTab,
}) {
  if (!showKeyModal) return null;

  const activeKey = aiProvider === 'gemini' ? apiKey : aiProvider === 'openai' ? openaiKey : qwenKey;

  const handleKeyDown = (e) => {
    if (e.key !== 'Enter' || !e.target.value.trim()) return;
    const val = e.target.value.trim();
    if (aiProvider === 'gemini') setApiKey(val);
    if (aiProvider === 'openai') {
      setOpenaiKeyDraft(val);
      setOpenaiKey(val);
      localStorage.setItem('openaiKey_v1', encrypt(val));
    }
    if (aiProvider === 'qwen') {
      setQwenKeyDraft(val);
      setQwenKey(val);
      localStorage.setItem('qwenKey_v1', encrypt(val));
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={() => setShowKeyModal(false)}>
      <div className="bg-[#18181b] border border-white/10 rounded-2xl p-6 max-w-md w-full mx-4 space-y-4 shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <h2 className="text-lg font-bold text-white">
          {`API Key ${aiProvider.toUpperCase()} Wajib`}
        </h2>
        <p className="text-sm text-zinc-400">
          Hits Pemuda Batak membutuhkan API key provider terpilih (<strong className="text-zinc-200">{aiProvider.toUpperCase()}</strong>).
        </p>

        <div className={`rounded-lg p-4 space-y-2 border ${!activeKey ? 'bg-blue-500/5 border-blue-500/30' : 'bg-white/5 border-white/10 opacity-70'}`}>
          <p className="text-xs font-semibold text-zinc-200 flex items-center gap-2">
            {activeKey ? <Check size={12} className="text-green-400" /> : <AlertTriangle size={12} className="text-amber-400" />}
            API Key {aiProvider.toUpperCase()} {activeKey && <span className="text-green-400">— sudah diatur</span>}
          </p>
          {!activeKey && (
            <>
              {aiProvider === 'gemini' && (
                <ol className="text-xs text-zinc-400 space-y-1 list-decimal list-inside">
                  <li>Buka <a href="https://aistudio.google.com/app/apikey" target="_blank" rel="noopener noreferrer" className="text-blue-400 underline">aistudio.google.com/app/apikey</a></li>
                  <li>Masuk dengan akun Google Anda</li>
                  <li>Klik "Create API Key"</li>
                  <li>Salin key lalu tempel di bawah</li>
                </ol>
              )}
              <input
                type="text"
                placeholder={`Tempel API key ${aiProvider.toUpperCase()} Anda di sini...`}
                className="w-full bg-black/50 border border-white/20 rounded-lg px-4 py-2.5 text-sm text-white placeholder-zinc-600 focus:outline-none focus:border-blue-500"
                onKeyDown={handleKeyDown}
              />
            </>
          )}
        </div>

        <div className="flex gap-3">
          <button
            onClick={() => setShowKeyModal(false)}
            className="flex-1 text-sm text-zinc-400 py-2 rounded-lg border border-white/10 hover:bg-white/5 transition-colors"
          >
            Batal
          </button>
          <button
            onClick={() => { setShowKeyModal(false); setActiveTab('settings'); }}
            className="flex-1 text-sm text-white py-2 rounded-lg bg-blue-600 hover:bg-blue-500 transition-colors font-medium"
          >
            Buka Pengaturan
          </button>
        </div>
      </div>
    </div>
  );
}
