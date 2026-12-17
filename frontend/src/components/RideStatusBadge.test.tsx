import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { RideStatusBadge } from './RideStatusBadge';

describe('RideStatusBadge', () => {
  it('shows Ukrainian label for active status', () => {
    render(<RideStatusBadge status="assigned" />);
    const badge = screen.getByRole('status');
    expect(badge).toHaveTextContent('Водій прямує до вас');
    expect(badge).toHaveClass('badge--active');
  });

  it('uses danger tone for cancelled ride', () => {
    render(<RideStatusBadge status="cancelled" />);
    expect(screen.getByRole('status')).toHaveClass('badge--danger');
  });

  it('uses done tone for completed ride', () => {
    render(<RideStatusBadge status="completed" />);
    expect(screen.getByRole('status')).toHaveClass('badge--done');
  });
});
