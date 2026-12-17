export type RideStatus =
  | 'created'
  | 'assigned'
  | 'driver_arrived'
  | 'in_progress'
  | 'completed'
  | 'cancelled';

export const STATUS_LABELS: Record<RideStatus, string> = {
  created: 'Шукаємо водія',
  assigned: 'Водій прямує до вас',
  driver_arrived: 'Водій очікує',
  in_progress: 'Поїздка триває',
  completed: 'Поїздку завершено',
  cancelled: 'Поїздку скасовано',
};

const ACTIVE: ReadonlySet<RideStatus> = new Set(['created', 'assigned', 'driver_arrived', 'in_progress']);

export function isActive(status: RideStatus): boolean {
  return ACTIVE.has(status);
}

/** Українська форма слова «хвилина» для числа n: 1 хвилина, 2 хвилини, 5 хвилин. */
export function minutesWord(n: number): string {
  const mod10 = n % 10;
  const mod100 = n % 100;
  if (mod10 === 1 && mod100 !== 11) return 'хвилина';
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return 'хвилини';
  return 'хвилин';
}

export function formatEta(minutes: number): string {
  if (!Number.isFinite(minutes) || minutes < 0) return 'ETA невідомий';
  if (minutes === 0) return 'Водій уже на місці';
  return `Прибуття через ${minutes} ${minutesWord(minutes)}`;
}
