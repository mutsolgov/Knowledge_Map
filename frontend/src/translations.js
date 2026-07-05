export const TYPE_TRANSLATIONS = {
  Material: 'Материал',
  Process: 'Процесс',
  Equipment: 'Оборудование',
  Property: 'Свойство',
  Experiment: 'Эксперимент',
  Publication: 'Публикация',
  Expert: 'Эксперт',
  Facility: 'Предприятие',
  Conclusion: 'Вывод',
  Geography: 'География',
};

export function translateType(type) {
  return TYPE_TRANSLATIONS[type] || type;
}
