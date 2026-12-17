import { describe, expect, it } from 'vitest';
import { formatEta, isActive, minutesWord } from './rideStatus';

describe('minutesWord', () => {
  it.each([
    [1, 'хвилина'],
    [2, 'хвилини'],
    [4, 'хвилини'],
    [5, 'хвилин'],
    [11, 'хвилин'],
    [12, 'хвилин'],
    [21, 'хвилина'],
    [22, 'хвилини'],
  ])('%i -> %s', (n, word) => {
    expect(minutesWord(n)).toBe(word);
  });
});

describe('formatEta', () => {
  it('formats minutes', () => {
    expect(formatEta(4)).toBe('Прибуття через 4 хвилини');
  });
  it('handles zero and invalid values', () => {
    expect(formatEta(0)).toBe('Водій уже на місці');
    expect(formatEta(-1)).toBe('ETA невідомий');
    expect(formatEta(Number.NaN)).toBe('ETA невідомий');
  });
});

describe('isActive', () => {
  it('treats only unfinished rides as active', () => {
    expect(isActive('in_progress')).toBe(true);
    expect(isActive('completed')).toBe(false);
    expect(isActive('cancelled')).toBe(false);
  });
});
