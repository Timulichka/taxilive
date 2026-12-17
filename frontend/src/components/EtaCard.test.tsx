import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { EtaCard } from './EtaCard';

describe('EtaCard', () => {
  it('renders driver, ETA and distance', () => {
    render(<EtaCard driverName="Олександр" carPlate="AA 1234 KT" distanceKm={1.14} etaMin={4} />);
    expect(screen.getByRole('heading', { name: 'Олександр' })).toBeInTheDocument();
    expect(screen.getByText('Прибуття через 4 хвилини')).toBeInTheDocument();
    expect(screen.getByText('1.1 км до точки подачі')).toBeInTheDocument();
  });

  it('shows waiting text when coordinates are unknown', () => {
    render(<EtaCard driverName="Олександр" carPlate="AA 1234 KT" distanceKm={null} etaMin={null} />);
    expect(screen.getByText('Очікуємо координати водія…')).toBeInTheDocument();
  });
});
