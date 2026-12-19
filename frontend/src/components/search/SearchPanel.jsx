import React from 'react';

const SearchPanel = ({
  searchQuery,
  setSearchQuery,
  searchType,
  setSearchType,
  onSearch,
  loading
}) => {
  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !loading) {
      onSearch();
    }
  };

  return (
    <div className="search-panel-content">
      <div className="search-type-selector">
        <button
          className={`search-type-btn ${searchType === 'serial' ? 'active' : ''}`}
          onClick={() => setSearchType('serial')}
        >
          🔍 Серийный номер
        </button>
        <button
          className={`search-type-btn ${searchType === 'tab' ? 'active' : ''}`}
          onClick={() => setSearchType('tab')}
        >
          👤 Табельный номер
        </button>
        <button
          className={`search-type-btn ${searchType === 'arm' ? 'active' : ''}`}
          onClick={() => setSearchType('arm')}
        >
          🖥️ Наименование АРМ
        </button>
      </div>

      <div className="search-input-group">
        <input
          type="text"
          className="search-input"
          placeholder={
            searchType === 'serial' ? 'Введите серийный номер...' :
            searchType === 'tab' ? 'Введите табельный номер...' :
            'Введите наименование АРМ...'
          }
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          onKeyPress={handleKeyPress}
          disabled={loading}
        />
        <button
          className="search-button"
          onClick={onSearch}
          disabled={loading || !searchQuery.trim()}
        >
          {loading ? '⏳' : '🔍'}
        </button>
      </div>

      <div className="search-hints">
        <p className="hint-title">Подсказки:</p>
        <ul>
          {searchType === 'serial' && (
            <>
              <li>Точный поиск по серийному номеру</li>
              <li>Например: SN-12345</li>
            </>
          )}
          {searchType === 'tab' && (
            <>
              <li>Поиск устройств по табельному номеру сотрудника</li>
              <li>Например: 00000123</li>
            </>
          )}
          {searchType === 'arm' && (
            <>
              <li>Поиск всех устройств АРМ по наименованию</li>
              <li>Например: АРМ-001</li>
            </>
          )}
        </ul>
      </div>
    </div>
  );
};

export default SearchPanel;
