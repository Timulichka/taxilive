import { STATUS_LABELS, isActive, type RideStatus } from '../rideStatus';

interface Props {
  status: RideStatus;
}

export function RideStatusBadge({ status }: Props) {
  const tone = status === 'cancelled' ? 'danger' : isActive(status) ? 'active' : 'done';
  return (
    <span role="status" className={`badge badge--${tone}`} data-status={status}>
      {STATUS_LABELS[status]}
    </span>
  );
}
