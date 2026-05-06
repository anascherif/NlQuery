'use client';

import { useState, useEffect, useCallback } from 'react';
import {
  Database, Plus, X, Eye, EyeOff, Loader2, CheckCircle2,
  XCircle, AlertCircle, Trash2, Star, Wifi, WifiOff, Plug,
} from 'lucide-react';
import {
  ConnectionInfo,
  getConnections,
  createConnection,
  deleteConnection,
  testConnection,
  setDefaultConnection,
} from '@/lib/api';

interface ConnectionManagerProps {
  isOpen: boolean;
  onClose: () => void;
  sessionId: string;
  onConnectionsChanged?: () => void;
}

interface FormData {
  name: string;
  host: string;
  port: number;
  database: string;
  username: string;
  password: string;
}

const initialFormData: FormData = {
  name: '',
  host: '',
  port: 3306,
  database: '',
  username: '',
  password: '',
};

type TestState = 'idle' | 'testing' | 'success' | 'failed';

export function ConnectionManager({
  isOpen,
  onClose,
  sessionId,
  onConnectionsChanged,
}: ConnectionManagerProps) {
  const [connections, setConnections] = useState<ConnectionInfo[]>([]);
  const [showAddForm, setShowAddForm] = useState(false);
  const [formData, setFormData] = useState<FormData>(initialFormData);
  const [showPassword, setShowPassword] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [testingId, setTestingId] = useState<string | null>(null);
  const [testResults, setTestResults] = useState<Record<string, { state: TestState; message: string }>>({});
  const [loading, setLoading] = useState(true);

  const fetchConnections = useCallback(async () => {
    try {
      setLoading(true);
      const data = await getConnections({ sessionId });
      setConnections(data.connections);
    } catch (err) {
      console.error('Failed to load connections:', err);
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    if (isOpen) {
      fetchConnections();
    }
  }, [isOpen, fetchConnections]);

  const handleSave = async () => {
    setSaving(true);
    setSaveError('');

    try {
      await createConnection({
        ...formData,
        sessionId,
      });
      setFormData(initialFormData);
      setShowAddForm(false);
      await fetchConnections();
      onConnectionsChanged?.();
    } catch (err: any) {
      setSaveError(err.message || 'Failed to save connection');
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async (id: string) => {
    setTestingId(id);
    setTestResults((prev) => ({ ...prev, [id]: { state: 'testing', message: 'Testing connection...' } }));

    try {
      const result = await testConnection(id, sessionId);
      setTestResults((prev) => ({
        ...prev,
        [id]: {
          state: result.success ? 'success' : 'failed',
          message: result.message,
        },
      }));
      await fetchConnections();
    } catch (err: any) {
      setTestResults((prev) => ({
        ...prev,
        [id]: { state: 'failed', message: err.message || 'Test failed' },
      }));
    } finally {
      setTestingId(null);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteConnection(id, sessionId);
      await fetchConnections();
      onConnectionsChanged?.();
    } catch (err) {
      console.error('Failed to delete connection:', err);
    }
  };

  const handleSetDefault = async (id: string) => {
    try {
      await setDefaultConnection(id, sessionId);
      await fetchConnections();
      onConnectionsChanged?.();
    } catch (err) {
      console.error('Failed to set default:', err);
    }
  };

  const getStatusBadge = (conn: ConnectionInfo) => {
    const testResult = testResults[conn.id];
    const status = testResult?.state === 'success' ? 'connected'
      : testResult?.state === 'failed' ? 'failed'
      : conn.status;

    switch (status) {
      case 'connected':
        return (
          <span className="connection-badge connection-badge-connected">
            <CheckCircle2 size={12} />
            Connected
          </span>
        );
      case 'failed':
        return (
          <span className="connection-badge connection-badge-failed">
            <XCircle size={12} />
            Failed
          </span>
        );
      default:
        return (
          <span className="connection-badge connection-badge-untested">
            <AlertCircle size={12} />
            Untested
          </span>
        );
    }
  };

  if (!isOpen) return null;

  return (
    <div className="connection-modal-overlay" onClick={onClose}>
      <div className="connection-modal" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="connection-modal-header">
          <div className="flex items-center gap-3">
            <div className="connection-icon-wrapper">
              <Database size={20} className="text-cyan-400" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-foreground">Database Connections</h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                Manage your database connections
              </p>
            </div>
          </div>
          <button onClick={onClose} className="connection-close-btn">
            <X size={18} />
          </button>
        </div>

        {/* Content */}
        <div className="connection-modal-body">
          {/* Connection List */}
          {loading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 size={24} className="text-cyan-400 animate-spin" />
            </div>
          ) : connections.length === 0 && !showAddForm ? (
            <div className="connection-empty-state">
              <div className="connection-empty-icon">
                <Plug size={32} className="text-muted-foreground" />
              </div>
              <p className="text-sm text-muted-foreground mb-1">No connections yet</p>
              <p className="text-xs text-muted-foreground/60">
                Add a database connection to start querying
              </p>
            </div>
          ) : (
            <div className="connection-list">
              {connections.map((conn) => (
                <div key={conn.id} className="connection-card">
                  <div className="connection-card-header">
                    <div className="flex items-center gap-3 min-w-0">
                      <div className={`connection-status-dot ${
                        conn.status === 'connected' ? 'bg-emerald-400' :
                        conn.status === 'failed' ? 'bg-red-400' : 'bg-amber-400'
                      }`} />
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-semibold text-foreground truncate">
                            {conn.name}
                          </h3>
                          {conn.is_default && (
                            <span className="connection-default-badge">
                              <Star size={10} /> Default
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-muted-foreground mt-0.5 truncate">
                          {conn.username}@{conn.host}:{conn.port}/{conn.database}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {getStatusBadge(conn)}
                    </div>
                  </div>

                  {/* Test result message */}
                  {testResults[conn.id] && testResults[conn.id].state !== 'idle' && (
                    <div className={`connection-test-result ${
                      testResults[conn.id].state === 'success' ? 'connection-test-success' :
                      testResults[conn.id].state === 'failed' ? 'connection-test-failed' :
                      'connection-test-loading'
                    }`}>
                      {testResults[conn.id].state === 'testing' && (
                        <Loader2 size={12} className="animate-spin shrink-0" />
                      )}
                      {testResults[conn.id].state === 'success' && (
                        <CheckCircle2 size={12} className="shrink-0 connection-success-check" />
                      )}
                      {testResults[conn.id].state === 'failed' && (
                        <XCircle size={12} className="shrink-0" />
                      )}
                      <span className="text-xs truncate">{testResults[conn.id].message}</span>
                    </div>
                  )}

                  {/* Actions */}
                  <div className="connection-card-actions">
                    <button
                      onClick={() => handleTest(conn.id)}
                      disabled={testingId === conn.id}
                      className="connection-action-btn connection-action-test"
                    >
                      {testingId === conn.id ? (
                        <Loader2 size={13} className="animate-spin" />
                      ) : (
                        <Wifi size={13} />
                      )}
                      Test
                    </button>
                    {!conn.is_default && (
                      <button
                        onClick={() => handleSetDefault(conn.id)}
                        className="connection-action-btn connection-action-default"
                      >
                        <Star size={13} />
                        Set Default
                      </button>
                    )}
                    <button
                      onClick={() => handleDelete(conn.id)}
                      className="connection-action-btn connection-action-delete"
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Add Connection Form */}
          {showAddForm && (
            <div className="connection-form-container">
              <div className="connection-form-header">
                <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
                  <Plus size={16} className="text-cyan-400" />
                  New Connection
                </h3>
              </div>

              <div className="connection-form-grid">
                <div className="connection-form-field connection-form-field-full">
                  <label className="connection-label">Connection Name</label>
                  <input
                    type="text"
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    placeholder="e.g., Production DB"
                    className="connection-input"
                    id="conn-name"
                  />
                </div>

                <div className="connection-form-field">
                  <label className="connection-label">Host</label>
                  <input
                    type="text"
                    value={formData.host}
                    onChange={(e) => setFormData({ ...formData, host: e.target.value })}
                    placeholder="db.example.com"
                    className="connection-input"
                    id="conn-host"
                  />
                </div>

                <div className="connection-form-field">
                  <label className="connection-label">Port</label>
                  <input
                    type="number"
                    value={formData.port}
                    onChange={(e) => setFormData({ ...formData, port: parseInt(e.target.value) || 3306 })}
                    className="connection-input"
                    id="conn-port"
                  />
                </div>

                <div className="connection-form-field connection-form-field-full">
                  <label className="connection-label">Database Name</label>
                  <input
                    type="text"
                    value={formData.database}
                    onChange={(e) => setFormData({ ...formData, database: e.target.value })}
                    placeholder="my_database"
                    className="connection-input"
                    id="conn-database"
                  />
                </div>

                <div className="connection-form-field">
                  <label className="connection-label">Username</label>
                  <input
                    type="text"
                    value={formData.username}
                    onChange={(e) => setFormData({ ...formData, username: e.target.value })}
                    placeholder="db_user"
                    className="connection-input"
                    id="conn-username"
                  />
                </div>

                <div className="connection-form-field">
                  <label className="connection-label">Password</label>
                  <div className="relative">
                    <input
                      type={showPassword ? 'text' : 'password'}
                      value={formData.password}
                      onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                      placeholder="••••••••"
                      className="connection-input pr-10"
                      id="conn-password"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-2 top-1/2 -translate-y-1/2 p-1 text-muted-foreground hover:text-foreground transition-colors"
                    >
                      {showPassword ? <EyeOff size={14} /> : <Eye size={14} />}
                    </button>
                  </div>
                </div>
              </div>

              {saveError && (
                <div className="connection-save-error">
                  <XCircle size={14} />
                  <span>{saveError}</span>
                </div>
              )}

              <div className="connection-form-actions">
                <button
                  onClick={() => {
                    setShowAddForm(false);
                    setFormData(initialFormData);
                    setSaveError('');
                  }}
                  className="connection-btn-cancel"
                >
                  Cancel
                </button>
                <button
                  onClick={handleSave}
                  disabled={saving || !formData.name || !formData.host || !formData.database || !formData.username || !formData.password}
                  className="connection-btn-save"
                >
                  {saving ? (
                    <>
                      <Loader2 size={14} className="animate-spin" />
                      Saving...
                    </>
                  ) : (
                    <>
                      <CheckCircle2 size={14} />
                      Save Connection
                    </>
                  )}
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="connection-modal-footer">
          {!showAddForm && (
            <button
              onClick={() => setShowAddForm(true)}
              className="connection-btn-add"
            >
              <Plus size={16} />
              Add Connection
            </button>
          )}
        </div>
      </div>
    </div>
  );
}


// ── Connection Selector Dropdown ──

interface ConnectionSelectorProps {
  connections: ConnectionInfo[];
  selectedId: string | null;
  onChange: (id: string | null) => void;
  loading?: boolean;
}

export function ConnectionSelector({
  connections,
  selectedId,
  onChange,
  loading,
}: ConnectionSelectorProps) {
  if (connections.length === 0) return null;

  return (
    <div className="connection-selector">
      <div className="connection-selector-icon">
        <Database size={14} className="text-cyan-400" />
      </div>
      <select
        value={selectedId || ''}
        onChange={(e) => onChange(e.target.value || null)}
        className="connection-selector-select"
        disabled={loading}
        id="connection-selector"
      >
        <option value="" className="bg-background">Default Connection</option>
        {connections.map((conn) => (
          <option key={conn.id} value={conn.id} className="bg-background">
            {conn.name} {conn.is_default ? '(Default)' : ''} — {conn.status === 'connected' ? '●' : conn.status === 'failed' ? '○' : '◌'}
          </option>
        ))}
      </select>
    </div>
  );
}
