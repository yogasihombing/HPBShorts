import { useState } from 'react';

export default function useAppUI() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [showScheduleWeek, setShowScheduleWeek] = useState(false);
  const [syncedTime, setSyncedTime] = useState(0);
  const [isSyncedPlaying, setIsSyncedPlaying] = useState(false);
  const [syncTrigger, setSyncTrigger] = useState(0);

  const handleClipPlay = (startTime) => {
    setSyncedTime(startTime);
    setIsSyncedPlaying(true);
    setSyncTrigger((prev) => prev + 1);
  };

  const handleClipPause = () => {
    setIsSyncedPlaying(false);
  };

  return {
    activeTab, setActiveTab,
    showScheduleWeek, setShowScheduleWeek,
    syncedTime,
    isSyncedPlaying,
    syncTrigger,
    handleClipPlay,
    handleClipPause,
  };
}
