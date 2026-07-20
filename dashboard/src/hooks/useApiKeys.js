import { useState, useEffect } from 'react';
import { getApiUrl } from '../config';

const SECRET_KEY = import.meta.env.VITE_ENCRYPTION_KEY;
if (!SECRET_KEY) {
  console.warn('[HPBShorts] VITE_ENCRYPTION_KEY tidak diset. API keys tidak akan dienkripsi dengan aman.');
}
export const EFFECTIVE_KEY = SECRET_KEY || Math.random().toString(36);
const ENCRYPTION_PREFIX = 'ENC:';

export const encrypt = (text) => {
  if (!text) return '';
  try {
    const xor = text.split('').map((c, i) =>
      String.fromCharCode(c.charCodeAt(0) ^ EFFECTIVE_KEY.charCodeAt(i % EFFECTIVE_KEY.length))
    ).join('');
    return ENCRYPTION_PREFIX + btoa(xor);
  } catch (e) {
    console.error('Encryption failed', e);
    return text;
  }
};

export const decrypt = (text) => {
  if (!text) return '';
  if (text.startsWith(ENCRYPTION_PREFIX)) {
    try {
      const raw = text.slice(ENCRYPTION_PREFIX.length);
      const xor = atob(raw);
      const result = xor.split('').map((c, i) =>
        String.fromCharCode(c.charCodeAt(0) ^ EFFECTIVE_KEY.charCodeAt(i % EFFECTIVE_KEY.length))
      ).join('');
      return result;
    } catch (_) {
      return '';
    }
  }
  return text;
};

export default function useApiKeys() {
  const [aiProvider, setAiProvider] = useState(() => localStorage.getItem('ai_provider') || 'openai');
  const [apiKey, setApiKey] = useState(localStorage.getItem('gemini_key') || '');
  const [openaiKey, setOpenaiKey] = useState(() => {
    const stored = localStorage.getItem('openaiKey_v1');
    return stored ? decrypt(stored) : '';
  });
  const [openaiKeyDraft, setOpenaiKeyDraft] = useState('');
  const [qwenKey, setQwenKey] = useState(() => {
    const stored = localStorage.getItem('qwenKey_v1');
    return stored ? decrypt(stored) : '';
  });
  const [qwenKeyDraft, setQwenKeyDraft] = useState('');
  const [uploadPostKey, setUploadPostKey] = useState(() => {
    const stored = localStorage.getItem('uploadPostKey_v3');
    return stored ? decrypt(stored) : '';
  });
  const [elevenLabsKey, setElevenLabsKey] = useState(() => {
    const stored = localStorage.getItem('elevenLabsKey_v1');
    return stored ? decrypt(stored) : '';
  });
  const [falKey, setFalKey] = useState(() => {
    const stored = localStorage.getItem('falKey_v1');
    return stored ? decrypt(stored) : '';
  });
  const [uploadUserId, setUploadUserId] = useState(() => localStorage.getItem('uploadUserId') || '');
  const [userProfiles, setUserProfiles] = useState([]);
  const [showKeyModal, setShowKeyModal] = useState(false);
  const [serverKeys, setServerKeys] = useState({
    gemini: false, openai: false, qwen: false,
    elevenlabs: false, fal: false, uploadpost: false,
  });

  useEffect(() => {
    const loadConfig = async () => {
      try {
        const res = await fetch(getApiUrl('/api/config'));
        if (!res.ok) return;
        const data = await res.json();
        if (data?.serverKeys) {
          setServerKeys({
            gemini: !!data.serverKeys.gemini,
            openai: !!data.serverKeys.openai,
            qwen: !!data.serverKeys.qwen,
            elevenlabs: !!data.serverKeys.elevenlabs,
            fal: !!data.serverKeys.fal,
            uploadpost: !!data.serverKeys.uploadpost,
          });
        }
      } catch (_) { /* non-blocking */ }
    };
    loadConfig();
  }, []);

  useEffect(() => {
    if (apiKey) localStorage.setItem('gemini_key', apiKey);
  }, [apiKey]);

  useEffect(() => {
    localStorage.setItem('ai_provider', aiProvider);
  }, [aiProvider]);

  useEffect(() => {
    setOpenaiKeyDraft(openaiKey || '');
  }, [openaiKey]);

  useEffect(() => {
    setQwenKeyDraft(qwenKey || '');
  }, [qwenKey]);

  useEffect(() => {
    if (uploadPostKey) localStorage.setItem('uploadPostKey_v3', encrypt(uploadPostKey));
    if (uploadUserId) localStorage.setItem('uploadUserId', uploadUserId);
  }, [uploadPostKey, uploadUserId]);

  useEffect(() => {
    if (elevenLabsKey) localStorage.setItem('elevenLabsKey_v1', encrypt(elevenLabsKey));
  }, [elevenLabsKey]);

  useEffect(() => {
    if (falKey) localStorage.setItem('falKey_v1', encrypt(falKey));
  }, [falKey]);

  useEffect(() => {
    if (uploadPostKey && userProfiles.length === 0) fetchUserProfiles();
  }, [uploadPostKey]); // eslint-disable-line react-hooks/exhaustive-deps

  const saveOpenaiKey = () => {
    const value = openaiKeyDraft.trim();
    setOpenaiKey(value);
    if (value) localStorage.setItem('openaiKey_v1', encrypt(value));
    else localStorage.removeItem('openaiKey_v1');
  };

  const saveQwenKey = () => {
    const value = qwenKeyDraft.trim();
    setQwenKey(value);
    if (value) localStorage.setItem('qwenKey_v1', encrypt(value));
    else localStorage.removeItem('qwenKey_v1');
  };

  const fetchUserProfiles = async () => {
    if (!uploadPostKey) return;
    try {
      const res = await fetch(getApiUrl('/api/social/user'), {
        headers: { 'X-Upload-Post-Key': uploadPostKey },
      });
      if (!res.ok) throw new Error('Gagal mengambil data');
      const data = await res.json();
      if (data.profiles && data.profiles.length > 0) {
        setUserProfiles(data.profiles);
        if (!uploadUserId) setUploadUserId(data.profiles[0].username);
      } else {
        alert('Tidak ada profil ditemukan untuk API key ini.');
      }
    } catch (e) {
      alert('Gagal mengambil profil pengguna. Silakan cek key.');
      console.error(e);
    }
  };

  return {
    aiProvider, setAiProvider,
    apiKey, setApiKey,
    openaiKey, setOpenaiKey,
    openaiKeyDraft, setOpenaiKeyDraft,
    qwenKey, setQwenKey,
    qwenKeyDraft, setQwenKeyDraft,
    uploadPostKey, setUploadPostKey,
    elevenLabsKey, setElevenLabsKey,
    falKey, setFalKey,
    uploadUserId, setUploadUserId,
    userProfiles, setUserProfiles,
    showKeyModal, setShowKeyModal,
    serverKeys,
    saveOpenaiKey,
    saveQwenKey,
    fetchUserProfiles,
  };
}
