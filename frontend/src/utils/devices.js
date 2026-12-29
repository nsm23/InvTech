export const TYPES = [
  ['SYSTEM', 'Системный блок'], ['MONITOR', 'Монитор'], ['LAPTOP', 'Ноутбук'],
  ['TABLET', 'Планшет'], ['PHONE', 'Сотовый телефон'], ['TA', 'Стационарный телефон'],
  ['RAM', 'ОЗУ'], ['SSD', 'Жёсткий диск'], ['OTHER', 'Прочее'],
];

export const STATUSES = [
  ['NEW', 'Новый'], ['PVH', 'ПВХ'], ['ASSIGNED', 'Закреплён'], ['REPAIR', 'В ремонте'],
  ['WRITE_OFF', 'На списании'], ['WRITTEN_OFF', 'Списан'], ['RESERVED', 'Резерв'],
];

export const TRANSITIONS = {
  NEW: ['PVH', 'RESERVED'],
  PVH: ['ASSIGNED', 'RESERVED', 'WRITE_OFF'],
  ASSIGNED: ['REPAIR', 'PVH', 'WRITE_OFF', 'RESERVED'],
  REPAIR: ['ASSIGNED', 'PVH', 'WRITE_OFF'],
  WRITE_OFF: ['WRITTEN_OFF', 'ASSIGNED'],
  WRITTEN_OFF: [],
  RESERVED: ['PVH', 'ASSIGNED'],
};

export const typeLabel = (c) => (TYPES.find(([k]) => k === c) || [])[1] || c;
export const statusLabel = (c) => (STATUSES.find(([k]) => k === c) || [])[1] || c;
