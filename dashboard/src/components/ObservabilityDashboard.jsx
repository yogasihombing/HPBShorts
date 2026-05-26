import React, { useState, useEffect } from 'react';
import { getApiUrl } from '../config';

const ObservabilityDashboard = () => {
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [windowFilter, setWindowFilter] = useState('7d');
  const [includeJobs, setIncludeJobs] = useState(false);

  const fetchMetrics = async () => {
    setLoading(true);
    setError(null);
    
    try {
      const response = await fetch(getApiUrl(`/api/ops/metrics?window=${windowFilter}&include_jobs=${includeJobs}`));
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data = await response.json();
      setMetrics(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMetrics();
  }, [windowFilter, includeJobs]);

  const refreshData = () => {
    fetchMetrics();
  };

  if (loading) {
    return (
      <div className="p-6">
        <div className="flex justify-between items-center mb-6">
          <h1 className="text-2xl font-bold">Observability Dashboard</h1>
          <button
            onClick={refreshData}
            className="bg-blue-500 hover:bg-blue-600 text-white px-4 py-2 rounded-md"
          >
            Refresh
          </button>
        </div>
        <div className="text-center py-10">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-t-2 border-b-2 border-blue-500"></div>
          <p className="mt-2">Memuat metrik...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6">
        <div className="flex justify-between items-center mb-6">
          <h1 className="text-2xl font-bold">Observability Dashboard</h1>
          <button
            onClick={refreshData}
            className="bg-blue-500 hover:bg-blue-600 text-white px-4 py-2 rounded-md"
          >
            Refresh
          </button>
        </div>
        <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative" role="alert">
          <strong className="font-bold">Error: </strong>
          <span className="block sm:inline">{error}</span>
        </div>
      </div>
    );
  }

  if (!metrics) {
    return (
      <div className="p-6">
        <div className="flex justify-between items-center mb-6">
          <h1 className="text-2xl font-bold">Observability Dashboard</h1>
          <button
            onClick={refreshData}
            className="bg-blue-500 hover:bg-blue-600 text-white px-4 py-2 rounded-md"
          >
            Refresh
          </button>
        </div>
        <div className="text-center py-10">
          <p>Tidak ada metrik yang tersedia</p>
        </div>
      </div>
    );
  }

  const { summary, stage_metrics, failure_reasons, provider_usage, quality_gate, platform_metrics } = metrics;

  return (
    <div className="p-6">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-6 gap-4">
        <h1 className="text-2xl font-bold">Observability Dashboard</h1>
        <div className="flex flex-wrap gap-3">
          <select
            value={windowFilter}
            onChange={(e) => setWindowFilter(e.target.value)}
            className="border border-gray-300 rounded-md px-3 py-2"
          >
            <option value="24h">24 Jam Terakhir</option>
            <option value="7d">7 Hari Terakhir</option>
            <option value="30d">30 Hari Terakhir</option>
            <option value="all">Semua Waktu</option>
          </select>
          
          <label className="flex items-center space-x-2">
            <input
              type="checkbox"
              checked={includeJobs}
              onChange={(e) => setIncludeJobs(e.target.checked)}
              className="rounded"
            />
            <span>Sertakan Job Terbaru</span>
          </label>
          
          <button
            onClick={refreshData}
            className="bg-blue-500 hover:bg-blue-600 text-white px-4 py-2 rounded-md whitespace-nowrap"
          >
            Refresh
          </button>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        <div className="bg-white p-6 rounded-lg shadow border">
          <h3 className="text-lg font-semibold text-gray-700 mb-2">Total Jobs</h3>
          <p className="text-3xl font-bold text-blue-600">{summary.total_jobs}</p>
        </div>
        
        <div className="bg-white p-6 rounded-lg shadow border">
          <h3 className="text-lg font-semibold text-gray-700 mb-2">Success Rate</h3>
          <p className="text-3xl font-bold text-green-600">{(summary.success_rate * 100).toFixed(1)}%</p>
        </div>
        
        <div className="bg-white p-6 rounded-lg shadow border">
          <h3 className="text-lg font-semibold text-gray-700 mb-2">Total Clips</h3>
          <p className="text-3xl font-bold text-purple-600">{summary.total_clips}</p>
        </div>
        
        <div className="bg-white p-6 rounded-lg shadow border">
          <h3 className="text-lg font-semibold text-gray-700 mb-2">Published Clips</h3>
          <p className="text-3xl font-bold text-indigo-600">{summary.published_clips}</p>
        </div>
      </div>

      {/* Additional Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <div className="bg-white p-6 rounded-lg shadow border">
          <h3 className="text-lg font-semibold text-gray-700 mb-2">QA Diblokir</h3>
          <p className="text-3xl font-bold text-red-600">{summary.blocked_publish}</p>
        </div>
        
        <div className="bg-white p-6 rounded-lg shadow border">
          <h3 className="text-lg font-semibold text-gray-700 mb-2">QA Peringatan</h3>
          <p className="text-3xl font-bold text-yellow-600">{summary.warning_publish}</p>
        </div>
        
        <div className="bg-white p-6 rounded-lg shadow border">
          <h3 className="text-lg font-semibold text-gray-700 mb-2">Jobs Gagal</h3>
          <p className="text-3xl font-bold text-orange-600">{summary.failed_jobs}</p>
        </div>
      </div>

      {/* Stage Metrics */}
      <div className="mb-8">
        <h2 className="text-xl font-bold mb-4">Metrik Stage Proses</h2>
        <div className="overflow-x-auto">
          <table className="min-w-full bg-white border border-gray-200">
            <thead>
              <tr className="bg-gray-100">
                <th className="py-2 px-4 border-b text-left">Stage</th>
                <th className="py-2 px-4 border-b text-right">Berhasil</th>
                <th className="py-2 px-4 border-b text-right">Gagal</th>
                <th className="py-2 px-4 border-b text-right">Success Rate</th>
                <th className="py-2 px-4 border-b text-right">Avg Duration (ms)</th>
              </tr>
            </thead>
            <tbody>
              {stage_metrics.map((stage, index) => (
                <tr key={index} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                  <td className="py-2 px-4 border-b">{stage.stage}</td>
                  <td className="py-2 px-4 border-b text-right">{stage.success}</td>
                  <td className="py-2 px-4 border-b text-right">{stage.failed}</td>
                  <td className="py-2 px-4 border-b text-right">{(stage.success_rate * 100).toFixed(1)}%</td>
                  <td className="py-2 px-4 border-b text-right">{stage.avg_duration_ms !== null ? stage.avg_duration_ms.toFixed(2) : '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Failure Reasons */}
      <div className="mb-8">
        <h2 className="text-xl font-bold mb-4">Alasan Kegagalan Teratas</h2>
        <div className="overflow-x-auto">
          <table className="min-w-full bg-white border border-gray-200">
            <thead>
              <tr className="bg-gray-100">
                <th className="py-2 px-4 border-b text-left">Alasan</th>
                <th className="py-2 px-4 border-b text-right">Jumlah</th>
              </tr>
            </thead>
            <tbody>
              {failure_reasons.slice(0, 10).map((reason, index) => (
                <tr key={index} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                  <td className="py-2 px-4 border-b">{reason.reason}</td>
                  <td className="py-2 px-4 border-b text-right">{reason.count}</td>
                </tr>
              ))}
              {failure_reasons.length === 0 && (
                <tr>
                  <td className="py-2 px-4 border-b text-center" colSpan="2">Tidak ada alasan kegagalan</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Provider Usage */}
      <div className="mb-8">
        <h2 className="text-xl font-bold mb-4">Penggunaan Provider</h2>
        <div className="overflow-x-auto">
          <table className="min-w-full bg-white border border-gray-200">
            <thead>
              <tr className="bg-gray-100">
                <th className="py-2 px-4 border-b text-left">Provider</th>
                <th className="py-2 px-4 border-b text-right">Berhasil</th>
                <th className="py-2 px-4 border-b text-right">Gagal</th>
                <th className="py-2 px-4 border-b text-right">Total</th>
                <th className="py-2 px-4 border-b text-right">Success Rate</th>
                <th className="py-2 px-4 border-b text-right">Fallback</th>
              </tr>
            </thead>
            <tbody>
              {provider_usage.map((provider, index) => (
                <tr key={index} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                  <td className="py-2 px-4 border-b">{provider.provider}</td>
                  <td className="py-2 px-4 border-b text-right">{provider.success}</td>
                  <td className="py-2 px-4 border-b text-right">{provider.failed}</td>
                  <td className="py-2 px-4 border-b text-right">{provider.total}</td>
                  <td className="py-2 px-4 border-b text-right">{(provider.success_rate * 100).toFixed(1)}%</td>
                  <td className="py-2 px-4 border-b text-right">{provider.fallback_count}</td>
                </tr>
              ))}
              {provider_usage.length === 0 && (
                <tr>
                  <td className="py-2 px-4 border-b text-center" colSpan="6">Tidak ada data provider</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Quality Gate Metrics */}
      <div className="mb-8">
        <h2 className="text-xl font-bold mb-4">Metrik Quality Gate</h2>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
          <div className="bg-white p-4 rounded-lg shadow border text-center">
            <p className="text-sm text-gray-600">Lulus</p>
            <p className="text-2xl font-bold text-green-600">{quality_gate.passed}</p>
          </div>
          <div className="bg-white p-4 rounded-lg shadow border text-center">
            <p className="text-sm text-gray-600">Peringatan</p>
            <p className="text-2xl font-bold text-yellow-600">{quality_gate.warning}</p>
          </div>
          <div className="bg-white p-4 rounded-lg shadow border text-center">
            <p className="text-sm text-gray-600">Diblokir</p>
            <p className="text-2xl font-bold text-red-600">{quality_gate.blocked}</p>
          </div>
          <div className="bg-white p-4 rounded-lg shadow border text-center">
            <p className="text-sm text-gray-600">Total</p>
            <p className="text-2xl font-bold text-blue-600">{quality_gate.passed + quality_gate.warning + quality_gate.blocked}</p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <h3 className="text-lg font-semibold mb-2">Cek Gagal Teratas</h3>
            <div className="overflow-x-auto">
              <table className="min-w-full bg-white border border-gray-200">
                <thead>
                  <tr className="bg-gray-100">
                    <th className="py-2 px-4 border-b text-left">Cek</th>
                    <th className="py-2 px-4 border-b text-right">Jumlah</th>
                  </tr>
                </thead>
                <tbody>
                  {quality_gate.top_failed_checks.slice(0, 10).map((check, index) => (
                    <tr key={index} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                      <td className="py-2 px-4 border-b">{check.check_id}</td>
                      <td className="py-2 px-4 border-b text-right">{check.count}</td>
                    </tr>
                  ))}
                  {quality_gate.top_failed_checks.length === 0 && (
                    <tr>
                      <td className="py-2 px-4 border-b text-center" colSpan="2">Tidak ada cek gagal</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div>
            <h3 className="text-lg font-semibold mb-2">Alasan Pemblokiran Teratas</h3>
            <div className="overflow-x-auto">
              <table className="min-w-full bg-white border border-gray-200">
                <thead>
                  <tr className="bg-gray-100">
                    <th className="py-2 px-4 border-b text-left">Alasan</th>
                    <th className="py-2 px-4 border-b text-right">Jumlah</th>
                  </tr>
                </thead>
                <tbody>
                  {quality_gate.blocked_reason_leaderboard.slice(0, 10).map((reason, index) => (
                    <tr key={index} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                      <td className="py-2 px-4 border-b">{reason.reason}</td>
                      <td className="py-2 px-4 border-b text-right">{reason.count}</td>
                    </tr>
                  ))}
                  {quality_gate.blocked_reason_leaderboard.length === 0 && (
                    <tr>
                      <td className="py-2 px-4 border-b text-center" colSpan="2">Tidak ada alasan pemblokiran</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      {/* Platform Metrics */}
      <div className="mb-8">
        <h2 className="text-xl font-bold mb-4">Metrik Platform</h2>
        <div className="overflow-x-auto">
          <table className="min-w-full bg-white border border-gray-200">
            <thead>
              <tr className="bg-gray-100">
                <th className="py-2 px-4 border-b text-left">Platform</th>
                <th className="py-2 px-4 border-b text-right">Dipublikasi</th>
                <th className="py-2 px-4 border-b text-right">Dijadwalkan</th>
                <th className="py-2 px-4 border-b text-right">Diblokir</th>
                <th className="py-2 px-4 border-b text-right">Gagal</th>
                <th className="py-2 px-4 border-b text-right">Sudah Dipublikasi</th>
              </tr>
            </thead>
            <tbody>
              {platform_metrics.map((platform, index) => (
                <tr key={index} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                  <td className="py-2 px-4 border-b">{platform.platform}</td>
                  <td className="py-2 px-4 border-b text-right">{platform.published}</td>
                  <td className="py-2 px-4 border-b text-right">{platform.scheduled}</td>
                  <td className="py-2 px-4 border-b text-right">{platform.blocked}</td>
                  <td className="py-2 px-4 border-b text-right">{platform.failed}</td>
                  <td className="py-2 px-4 border-b text-right">{platform.already_published}</td>
                </tr>
              ))}
              {platform_metrics.length === 0 && (
                <tr>
                  <td className="py-2 px-4 border-b text-center" colSpan="6">Tidak ada metrik platform</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default ObservabilityDashboard;
