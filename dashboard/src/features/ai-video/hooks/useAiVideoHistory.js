import { useCallback, useEffect, useState } from 'react';
import { getAiVideoHistory, getAiVideoUsage } from '../api/aiVideoApi';

export const useAiVideoHistory = () => {
  const [history, setHistory] = useState([]);
  const [usage, setUsage] = useState(null);

  const loadHistory = useCallback(async () => {
    try {
      const data = await getAiVideoHistory(20);
      setHistory(Array.isArray(data.jobs) ? data.jobs : []);
    } catch {
      setHistory([]);
    }
  }, []);

  const loadUsage = useCallback(async () => {
    try {
      const data = await getAiVideoUsage();
      setUsage(data);
    } catch {
      setUsage(null);
    }
  }, []);

  useEffect(() => {
    loadHistory();
    loadUsage();
  }, [loadHistory, loadUsage]);

  return { history, usage, loadHistory, loadUsage };
};
