import React, { useState, useRef } from 'react';
import { bulkUploadCommission, downloadCommissionTemplate } from '../../services/inventory';

const BulkUploadModal = ({ commission, onClose, onDone }) => {
  const [mode, setMode] = useState('text'); // text | excel
  const [text, setText] = useState('');
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const fileRef = useRef(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      let data;
      if (mode === 'excel') {
        if (!file) {
          setError('Выберите Excel файл');
          setLoading(false);
          return;
        }
        data = await bulkUploadCommission(commission.id, { file });
      } else {
        const serials = text.split(/[\n,;]+/).map(s => s.trim()).filter(Boolean);
        if (serials.length === 0) {
          setError('Введите хотя бы один серийный номер');
          setLoading(false);
          return;
        }
        data = await bulkUploadCommission(commission.id, { serials });
      }
      setResult(data);
      onDone?.();
    } catch (err) {
      setError(err.response?.data?.error || 'Ошибка загрузки');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>📤 Массовая загрузка — {commission.name}</h2>
          <button className="btn-close" onClick={onClose}>✕</button>
        </div>

        {result ? (
          <div className="modal-body">
            <div className="bulk-result">
              <h3>✅ Загрузка завершена!</h3>
              <div className="bulk-result-stats">
                <div>Внесено: <strong>{result.created}</strong></div>
                <div>Найдено в базе: <strong className="text-success">{result.found_in_db}</strong></div>
                <div>Не найдено: <strong className="text-warning">{result.not_found}</strong></div>
                <div>Источник: <strong>{result.source === 'EXCEL' ? '📤 Excel' : '📋 Массив'}</strong></div>
              </div>
              <p className="form-text">Смена #{result.shift_id} создана автоматически — результаты во вкладке "Сканирование"</p>
            </div>
            <div className="modal-footer">
              <button className="btn btn-primary" onClick={onClose}>Закрыть</button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit}>
            <div className="modal-body">
              {/* Переключатель режима */}
              <div className="bulk-mode-tabs">
                <button
                  type="button"
                  className={`tab-btn ${mode === 'text' ? 'active' : ''}`}
                  onClick={() => setMode('text')}
                >
                  📋 Списком
                </button>
                <button
                  type="button"
                  className={`tab-btn ${mode === 'excel' ? 'active' : ''}`}
                  onClick={() => setMode('excel')}
                >
                  📤 Excel
                </button>
              </div>

              {mode === 'text' ? (
                <div className="form-group">
                  <label>Серийные номера (с новой строки или через запятую)</label>
                  <textarea
                    className="form-control"
                    rows="8"
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    placeholder={'SN-12345\nSN-67890\nSN-11111'}
                    autoFocus
                  />
                  <small className="form-text">Можно скопировать столбец из Excel • максимум 1000</small>
                </div>
              ) : (
                <div className="form-group">
                  <label>Excel файл (колонка "Серийный номер")</label>
                  <div className="bulk-file-row">
                    <input
                      ref={fileRef}
                      type="file"
                      accept=".xlsx,.xls"
                      onChange={(e) => setFile(e.target.files[0])}
                    />
                    <button
                      type="button"
                      className="btn btn-small btn-secondary"
                      onClick={() => downloadCommissionTemplate(commission.id)}
                    >
                      📥 Скачать шаблон
                    </button>
                  </div>
                  {file && <small className="form-text">Выбран: {file.name}</small>}
                </div>
              )}

              {error && <div className="alert alert-error">{error}</div>}
            </div>

            <div className="modal-footer">
              <button type="button" className="btn btn-secondary" onClick={onClose}>Отмена</button>
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? '⏳ Загрузка...' : '📤 Загрузить'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};

export default BulkUploadModal;
