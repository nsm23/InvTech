import React from 'react';

const SearchPanel = ({
  searchQuery,
  setSearchQuery,
  searchType,
  setSearchType,
  onSearch,
  loading,
  isMassSearch
}) => {
  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !loading && !e.shiftKey) {
      if (!isMassSearch) {
        onSearch();
      }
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
        {isMassSearch ? (
          <textarea
            className="search-textarea"
            placeholder={
              searchType === 'serial' ? 'Введите серийные номера (каждый с новой строки или через запятую)...' :
              searchType === 'tab' ? 'Введите табельные номера...' :
              'Введите наименования АРМ...'
            }
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            disabled={loading}
            rows={8}
          />
        ) : (
          <input
            type="text"
            className="search-input"
            placeholder={
              searchType === 'serial' ? 'Введите часть серийного номера...' :
              searchType === 'tab' ? 'Введите табельный номер...' :
              'Введите часть наименования АРМ...'
            }
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyPress={handleKeyPress}
            disabled={loading}
          />
        )}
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
          {isMassSearch ? (
            <>
              <li>Введите несколько значений через запятую или с новой строки</li>
              <li>Можно копировать столбец из Excel</li>
              <li>Максимум 100 значений за один запрос</li>
            </>
          ) : (
            <>
              {searchType === 'serial' && (
                <>
                  <li>Частичный поиск по серийному номеру</li>
                  <li>Например: <code>12345</code> найдёт SN-12345, ABC-12345-XYZ</li>
                </>
              )}
              {searchType === 'tab' && (
                <>
                  <li>Точный поиск по табельному номеру</li>
                  <li>Например: <code>00000123</code></li>
                </>
              )}
              {searchType === 'arm' && (
                <>
                  <li>Частичный поиск по наименованию АРМ</li>
                  <li>Например: <code>MSK</code> найдёт MSK-115499, MSK-115500</li>
                  <li>Например: <code>115499</code> найдёт MSK-115499, PROD-115499</li>
                </>
              )}
            </>
          )}
        </ul>
      </div>
    </div>
  );
};

export default SearchPanel;
