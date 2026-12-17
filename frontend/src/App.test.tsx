import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import App from './App';

describe('App', () => {
  it('advances ride status in demo mode', () => {
    render(<App />);
    expect(screen.getByRole('status')).toHaveTextContent('Водій прямує до вас');
    fireEvent.click(screen.getByRole('button', { name: /Наступний статус/ }));
    expect(screen.getByRole('status')).toHaveTextContent('Водій очікує');
  });
});
