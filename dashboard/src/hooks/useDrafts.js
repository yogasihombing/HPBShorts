import { useState } from 'react';
import { listDrafts } from '../lib/draftsApi';

export default function useDrafts() {
  const [drafts, setDrafts] = useState([]);
  const [draftsLoading, setDraftsLoading] = useState(false);
  const [draftsError, setDraftsError] = useState('');
  const [showDraftsPanel, setShowDraftsPanel] = useState(false);

  const fetchDrafts = async () => {
    setDraftsLoading(true);
    setDraftsError('');
    try {
      setDrafts(await listDrafts());
    } catch (e) {
      setDraftsError(`Gagal memuat draft: ${e.message}`);
    } finally {
      setDraftsLoading(false);
    }
  };

  const handleOpenDrafts = () => {
    setShowDraftsPanel(true);
    fetchDrafts();
  };

  return {
    drafts,
    draftsLoading,
    draftsError, setDraftsError,
    showDraftsPanel, setShowDraftsPanel,
    fetchDrafts,
    handleOpenDrafts,
  };
}
