import React, { useState, useEffect } from 'react';
import { getDeviceDocuments, printDocument } from '../../services/documents';

const DeviceDocumentsModal = ({ device, onClose }) => {
  const [docs, setDocs] = useState([]);
  const [preview, setPreview] = useState(null);

  useEffect(() => {
    getDeviceDocuments(device.serial_number)
      .then((d) => setDocs(d.results || d))
      .catch(() => setDocs([]));
  }, [device.serial_number]);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content modal-preview" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>📄 Документы: {device.name}</h2>
          <button className="btn-close" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body">
          {preview ? (
            <>
              <button className="btn btn-small btn-secondary" style={{ marginBottom: '0.75rem' }}
                onClick={() => setPreview(null)}>← К списку документов</button>
              <iframe src={preview.replace(/^https?:\/\/[^/]+/, '')} title="Акт" className="doc-preview-frame" />
            </>
          ) : (
            <table className="ledger-table">
              <thead>
                <tr><th>Документ</th><th>Статус</th><th>Дата</th><th></th></tr>
              </thead>
              <tbody>
                {docs.map((d) => (
                  <tr key={d.id}>
                    <td>{d.doc_type_display}</td>
                    <td>{d.status_display}</td>
                    <td>{new Date(d.created_at).toLocaleDateString('ru-RU')}</td>
                    <td className="row-actions">
                      {d.scan && (
                        <button className="btn btn-small btn-primary" title="Предпросмотр"
                          onClick={() => setPreview(d.scan)}>👁️</button>
                      )}
                      {d.scan && (
                        <a className="btn btn-small btn-secondary" title="Скачать скан" href={d.scan} download>⬇️</a>
                      )}
                      <button className="btn btn-small btn-secondary" title="Печатная форма"
                        onClick={() => printDocument(d.id)}>🖨️</button>
                    </td>
                  </tr>
                ))}
                {docs.length === 0 && <tr><td colSpan={4}>Документов по этому устройству нет</td></tr>}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
};

export default DeviceDocumentsModal;
